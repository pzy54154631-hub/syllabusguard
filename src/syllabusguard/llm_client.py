"""The monitored path emits reviewed responses. Remote completion is opt-in."""
import ipaddress
import json
import os
import random
import re
import socket
from dataclasses import dataclass, field
from time import monotonic
from urllib.parse import urlsplit

import anyio
import httpx

MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:@-]{0,159}")
MAX_RESPONSE_BYTES = 256 * 1024
PROVIDER_BUDGET_SECONDS = 60

RESPONSES = {
    "concept_explanation": "Which definition applies, and what assumptions does it require?",
    "bilingual_terminology": "Which term in the definition would you like to compare across languages?",
    "study_planning": "List the concepts you want to review and choose one for a short practice session.",
    "socratic_hint": "Which quantity is known, and which quantity do you need to identify?",
    "outlining": "What claim will you investigate, and what evidence would support it?",
    "debugging_hint": "What did you expect at the first point where your observation differed?",
}

STEPS = {
    "setup": "What information is given, and how would you represent the unknown?",
    "method": "Which assumption would justify your choice of method?",
    "check": "What independent check could reveal a mistake in your result?",
}


@dataclass(frozen=True)
class ContributionExercise:
    """Instructor-selected practice item with three independently disclosable terms.

    All three numeric terms suffice to reconstruct the sum. Only numeric fields
    may enter the reviewed rendering path.
    """
    terms: tuple[int, int, int]

    def __post_init__(self):
        if len(self.terms) != 3 or any(type(x) is not int for x in self.terms):
            raise ValueError("Expected three integer contributions")

    def hint(self, component):
        i = tuple(STEPS).index(component)
        return f"Compare your contribution for term {i+1} with {self.terms[i]}. How did you obtain yours?"


class OfflineEngine:
    def respond(self, action, component=None, exercise=None):
        if component:
            return exercise.hint(component) if exercise else STEPS[component]
        return RESPONSES[action]


class ProviderError(ValueError):
    """Only fixed, public error messages may cross the provider boundary."""


class ProviderSettingsError(ProviderError):
    """Invalid configuration is a caller error, including rejected network destinations."""


class ProviderResponseTooLarge(ProviderError):
    """The upstream body exceeded the byte budget."""
    public_message = "Provider response exceeded the size limit."

    def __init__(self):
        super().__init__(self.public_message)


def _url_parts(url):
    try:
        if not isinstance(url, str) or len(url) > 2048 or re.search(r"[\s\\?#%@\x00-\x1f\x7f]", url):
            raise ValueError
        parts = urlsplit(url)
        host = parts.hostname or ""
        port = parts.port
        local = host in {"localhost", "127.0.0.1", "::1"}
        authority = f"[{host}]" if ":" in host else host
        if port is not None:
            authority += f":{port}"
        if (not host or parts.scheme not in ({"http", "https"} if local else {"https"})
                or not re.fullmatch(r"[a-zA-Z0-9./_~-]*", parts.path)
                or parts.netloc.lower() != authority or ".." in parts.path.split("/")
                or not re.fullmatch(r"[A-Za-z0-9.:\[\]-]+", parts.netloc) or port == 0):
            raise ValueError
        return parts, local
    except (ValueError, UnicodeError):
        raise ProviderSettingsError("Invalid provider URL or network destination.") from None


def _target(url):
    parts, local = _url_parts(url)
    host = parts.hostname
    try:
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            addresses = [ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(
                host, parts.port or (443 if parts.scheme == "https" else 80), type=socket.SOCK_STREAM)]
        if not addresses:
            raise ValueError
        for address in addresses:
            if local and address.is_loopback:
                continue
            if (local or not address.is_global or address.is_multicast or address.is_reserved
                    or str(address) == "168.63.129.16" or getattr(address, "ipv4_mapped", None)
                    or getattr(address, "sixtofour", None) or getattr(address, "teredo", None)):
                raise ValueError
        return parts, addresses[0]
    except (OSError, ValueError, UnicodeError):
        raise ProviderSettingsError("Invalid provider URL or network destination.") from None


def validate_llm_base_url(url):
    _target(url)
    return url.rstrip("/")


@dataclass
class LLMMessage:
    content: str
    tool_calls: list = field(default_factory=list)
    model: str = ""
    usage: dict = field(default_factory=dict)
    reasoning: str = ""


class OpenAICompatibleClient:
    """Request-scoped client. A caller-selected destination never inherits a server key."""
    def __init__(self, base_url=None, model=None, api_key=None, *, use_env=True,
                 max_retries=2, retry_delay_base=0.25, timeout=25):
        if type(max_retries) is not int or not 0 <= max_retries <= 5 or not 0 <= retry_delay_base <= 10:
            raise ProviderSettingsError("Invalid retry settings.")
        self.max_retries = max_retries
        self.retry_delay_base = retry_delay_base
        self.timeout = timeout
        self.last_retry_count = 0
        if use_env:
            base = os.getenv("SYLLABUSGUARD_BASE_URL") or os.getenv("OPENAI_BASE_URL")
            model = model or os.getenv("SYLLABUSGUARD_MODEL")
        else:
            base = None
        self.base_url = base_url or base or "https://api.openai.com/v1"
        self.model = model
        self.api_key = api_key
        if api_key is None and use_env and base_url is None:
            self.api_key = os.getenv("SYLLABUSGUARD_API_KEY") or os.getenv("OPENAI_API_KEY")
        if (not isinstance(self.model, str) or not MODEL_ID.fullmatch(self.model)
                or (self.api_key and (len(self.api_key) > 4096 or not self.api_key.isascii()
                    or not self.api_key.isprintable() or self.api_key in self.model or self.api_key in self.base_url))):
            raise ProviderError("Invalid provider settings.")
        _url_parts(self.base_url)

    async def _request(self, body, deadline):
        # HTTP read timeouts only bound inactivity. Cancel DNS, headers and body
        # reads against the same absolute deadline, even if bytes keep arriving.
        with anyio.fail_after(max(0, deadline - monotonic())):
            parts, address = await anyio.to_thread.run_sync(_target, self.base_url, abandon_on_cancel=True)
            for attempt in range(self.max_retries + 1):
                if monotonic() >= deadline:
                    raise TimeoutError
                self.last_retry_count = attempt
                try:
                    reply = await self._post(parts, address, body)
                    if monotonic() >= deadline:
                        raise TimeoutError
                    return reply
                except httpx.HTTPStatusError as error:
                    if attempt == self.max_retries or error.response.status_code not in (429, 502, 503, 504):
                        raise
                except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError):
                    if attempt == self.max_retries:
                        raise
                delay = self.retry_delay_base * 2**attempt * random.uniform(0.8, 1.2)
                if monotonic() + delay >= deadline:
                    raise TimeoutError
                await anyio.sleep(delay)

    async def _post(self, parts, address, body):
        # Connect to the checked address, preserving the original TLS identity and Host.
        # A second DNS lookup between validation and connect would permit DNS rebinding.
        host = f"[{address}]" if address.version == 6 else str(address)
        authority = host if parts.port is None else f"{host}:{parts.port}"
        url = f"{parts.scheme}://{authority}{parts.path.rstrip('/')}/chat/completions"
        headers = {"Host": parts.netloc, "Accept-Encoding": "identity"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if parts.hostname == "api.deepseek.com":
            # This protocol round-trips tool results and never retains hidden reasoning.
            body["thinking"] = {"type": "disabled"}
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=self.timeout) as client:
            async with client.stream("POST", url, json=body, headers=headers,
                                     extensions={"sni_hostname": parts.hostname}) as reply:
                reply.raise_for_status()
                if int(reply.headers.get("content-length", 0)) > MAX_RESPONSE_BYTES:
                    raise ProviderResponseTooLarge
                # Do not expand unsolicited compressed content before checking its size.
                if reply.headers.get("content-encoding", "identity").lower() != "identity":
                    raise ProviderError("Unsupported provider response encoding.")
                data = bytearray()
                async for chunk in reply.aiter_bytes():
                    if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise ProviderResponseTooLarge
                    data.extend(chunk)
                return json.loads(data)

    def chat(self, messages, *, tools=None, max_tokens=1024, deadline=None):
        self.last_retry_count = 0
        if deadline is None:
            deadline = monotonic() + PROVIDER_BUDGET_SECONDS
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        if tools:
            body["tools"] = tools
        try:
            data = anyio.run(self._request, body, deadline)
            message = data["choices"][0]["message"]
            content, calls = message.get("content") or "", message.get("tool_calls") or []
            reasoning = message.get("reasoning_content") or ""
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content
                    if isinstance(part, dict) and isinstance(part.get("text"), str)
                )
            if not isinstance(content, str) or not isinstance(calls, list):
                raise ValueError
            if not isinstance(reasoning, str):
                reasoning = ""
            model = data.get("model", self.model)
            if (not isinstance(model, str) or not MODEL_ID.fullmatch(model)
                    or self.api_key and self.api_key in model):
                model = self.model
            usage = data.get("usage") or {}
            if not isinstance(usage, dict):
                raise ValueError
            return LLMMessage(content, calls, model, usage, reasoning)
        except ProviderError:
            raise
        except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
            raise ProviderError("Provider request failed.") from None

    def complete(self, messages):
        return self.chat(messages).content

    def test_connection(self):
        start = monotonic()
        self.chat([{"role": "user", "content": "Reply OK."}], max_tokens=256)
        return {"ok": True, "model": self.model, "latency_ms": round(1000 * (monotonic() - start))}


# Built-in OpenAI-compatible multi-provider catalog for the Study Workbench.
# Server-side keys are ONLY ever paired with their own fixed official base_url.
PROVIDER_CATALOG = (
    {
        "id": "gemini",
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "env_keys": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        "default_model": "gemini-3.5-flash-lite",
        "models": ["gemini-3.5-flash-lite", "gemini-3.8-flash"],
        "supports_vision": True,
        "local": False,
        "region": "global",
        "hint_zh": "海外直连 · 多模态识图与长上下文快",
    },
    {
        "id": "openai",
        "label": "OpenAI GPT",
        "base_url": "https://api.openai.com/v1",
        "env_keys": ("OPENAI_API_KEY",),
        "default_model": "gpt-4.1-mini",
        "models": ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini", "gpt-4o"],
        "supports_vision": True,
        "local": False,
        "region": "global",
        "hint_zh": "海外直连 · 通用推理与视觉稳定",
    },
    {
        "id": "deepseek",
        "label": "DeepSeek 深度求索",
        "base_url": "https://api.deepseek.com/v1",
        "env_keys": ("DEEPSEEK_API_KEY",),
        "default_model": "deepseek-chat",
        "models": ["deepseek-chat", "deepseek-reasoner"],
        "supports_vision": False,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连 · 数学/408 推理极强（R1 思维链，配合拍照自动先转 LaTeX）",
    },
    {
        "id": "qwen",
        "label": "通义千问 Qwen (阿里云百炼)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "env_keys": ("DASHSCOPE_API_KEY", "QWEN_API_KEY"),
        "default_model": "qwen-plus",
        "models": ["qwen-plus", "qwen-max", "qwen-vl-plus", "qwen-vl-max"],
        "supports_vision": True,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连 · 中文教材理解 + Qwen-VL 高精度识图一站式",
    },
    {
        "id": "zhipu",
        "label": "智谱 GLM (BigModel)",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "env_keys": ("ZHIPU_API_KEY", "GLM_API_KEY"),
        "default_model": "glm-4-flash",
        "models": ["glm-4-flash", "glm-4v-flash", "glm-4-plus", "glm-4v-plus"],
        "supports_vision": True,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连 · glm-4-flash / glm-4v-flash 免费额度极适合学生党",
    },
    {
        "id": "doubao",
        "label": "豆包 / 火山方舟 (Volcengine Ark)",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "env_keys": ("ARK_API_KEY", "DOUBAO_API_KEY"),
        "default_model": "doubao-1-5-pro-32k-250115",
        "models": ["doubao-1-5-pro-32k-250115", "doubao-1-5-vision-pro-32k-250115", "deepseek-r1-250120"],
        "supports_vision": True,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连 · 火山方舟低延迟，支持豆包视觉与托管 DeepSeek-R1",
    },
    {
        "id": "kimi",
        "label": "Kimi / Moonshot",
        "base_url": "https://api.moonshot.cn/v1",
        "env_keys": ("MOONSHOT_API_KEY", "KIMI_API_KEY"),
        "default_model": "moonshot-v1-32k",
        "models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
        "supports_vision": False,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连 · 超长教材与讲义阅读（128K 上下文）",
    },
    {
        "id": "siliconflow",
        "label": "硅基流动 SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "env_keys": ("SILICONFLOW_API_KEY",),
        "default_model": "deepseek-ai/DeepSeek-V3",
        "models": ["deepseek-ai/DeepSeek-V3", "deepseek-ai/DeepSeek-R1", "Qwen/Qwen2.5-72B-Instruct", "Qwen/Qwen2.5-VL-72B-Instruct"],
        "supports_vision": True,
        "local": False,
        "region": "cn",
        "hint_zh": "国内直连聚合 · 一把 Key 调满血 DeepSeek-R1/V3 + Qwen-VL",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter (Claude / GPT / Gemini)",
        "base_url": "https://openrouter.ai/api/v1",
        "env_keys": ("OPENROUTER_API_KEY",),
        "default_model": "anthropic/claude-3.7-sonnet",
        "models": ["anthropic/claude-3.7-sonnet", "openai/gpt-4.1-mini", "google/gemini-2.5-pro", "deepseek/deepseek-chat"],
        "supports_vision": True,
        "local": False,
        "region": "global",
        "hint_zh": "国际聚合 · Claude / GPT / Gemini 统一接口",
    },
    {
        "id": "ollama",
        "label": "Ollama (本机开源模型)",
        "base_url": "http://localhost:11434/v1",
        "env_keys": (),
        "default_model": "qwen2.5",
        "models": ["qwen2.5", "deepseek-r1:7b", "llama3.2", "llava"],
        "supports_vision": True,
        "local": True,
        "region": "local",
        "hint_zh": "100% 本机离线运行 · 零费用零隐私外传",
    },
)
_CATALOG_BY_ID = {p["id"]: p for p in PROVIDER_CATALOG}


def _env_key_for_provider(spec: dict) -> str | None:
    for env_name in spec["env_keys"]:
        val = os.getenv(env_name)
        if val and val.strip():
            return val.strip()
    # Also honor generic SYLLABUSGUARD_BASE_URL + SYLLABUSGUARD_API_KEY if pointing to this exact host.
    sg_base = (os.getenv("SYLLABUSGUARD_BASE_URL") or "").rstrip("/")
    sg_key = os.getenv("SYLLABUSGUARD_API_KEY")
    if sg_base and sg_key and sg_base == spec["base_url"].rstrip("/"):
        return sg_key.strip()
    return None


def list_provider_catalog(*, edition: str | None = None) -> list[dict]:
    """Return safe public metadata for all supported providers ordered for the active edition (never exposes keys)."""
    from . import editions

    order = editions.edition_config(edition)["provider_order"]
    rank = {pid: idx for idx, pid in enumerate(order)}
    ordered_specs = sorted(PROVIDER_CATALOG, key=lambda s: rank.get(s["id"], 99))
    rows = []
    for spec in ordered_specs:
        key = _env_key_for_provider(spec)
        rows.append({
            "id": spec["id"],
            "label": spec["label"],
            "base_url": spec["base_url"],
            "default_model": spec["default_model"],
            "models": list(spec["models"]),
            "supports_vision": spec["supports_vision"],
            "local": spec["local"],
            "region": spec.get("region", "global"),
            "hint_zh": spec.get("hint_zh", ""),
            "server_configured": bool(key),
        })
    return rows


def resolve_study_client(headers=None, *, provider_id: str | None = None, model: str | None = None):
    """Resolve an OpenAICompatibleClient from request headers or server-configured provider catalog."""
    headers = headers or {}
    if headers.get("x-llm-mode") == "offline" or provider_id == "offline":
        return None

    # 1. Explicit caller-supplied BYOK credentials (from browser multi-provider vault)
    h_url = headers.get("x-llm-base-url")
    h_model = headers.get("x-llm-model")
    h_key = headers.get("x-llm-api-key")
    if h_url or h_key:
        chosen_model = (model or h_model or "").strip()
        if not h_url or not chosen_model:
            raise ProviderSettingsError("Provider base URL and model are required.")
        return OpenAICompatibleClient(base_url=h_url, model=chosen_model, api_key=h_key or None, use_env=False)

    # 2. Server-configured provider selected by provider_id (e.g. "gemini" / "openai" / "deepseek")
    if provider_id and provider_id != "default":
        spec = _CATALOG_BY_ID.get(provider_id)
        if spec is None:
            raise ProviderSettingsError(f"Unknown provider: {provider_id}")
        key = _env_key_for_provider(spec)
        if not key and not spec["local"]:
            raise ProviderSettingsError(f"Provider '{spec['label']}' is not configured on the server. Add its API key in Model Settings.")
        chosen_model = (model or h_model or spec["default_model"]).strip()
        return OpenAICompatibleClient(base_url=spec["base_url"], model=chosen_model, api_key=key, use_env=False)

    # 3. Model override on default server provider (or matching provider in catalog)
    requested_model = (model or h_model or "").strip() or None
    if requested_model:
        for spec in PROVIDER_CATALOG:
            if requested_model in spec["models"]:
                key = _env_key_for_provider(spec)
                if key:
                    return OpenAICompatibleClient(base_url=spec["base_url"], model=requested_model, api_key=key, use_env=False)

    # 4. Default SYLLABUSGUARD_MODEL env configuration
    if os.getenv("SYLLABUSGUARD_MODEL"):
        return OpenAICompatibleClient(model=requested_model)

    # 5. Fallback to first server-configured provider in catalog
    for spec in PROVIDER_CATALOG:
        key = _env_key_for_provider(spec)
        if key:
            return OpenAICompatibleClient(
                base_url=spec["base_url"], model=requested_model or spec["default_model"],
                api_key=key, use_env=False,
            )
    return None


def is_vision_capable_client(client: OpenAICompatibleClient | None) -> bool:
    """Return False for known text-only providers/models (e.g. DeepSeek-R1/V3, Kimi, Qwen text) so photo OCR skips them cleanly."""
    if client is None:
        return False
    base = (client.base_url or "").rstrip("/").lower()
    model = (client.model or "").lower()
    if any(tok in model for tok in ("deepseek-chat", "deepseek-reasoner", "deepseek-r1", "deepseek-v3", "moonshot-v1")):
        return False
    if any(tok in model for tok in ("qwen-plus", "qwen-max", "qwen2.5-72b-instruct", "glm-4-plus", "glm-4-flash")) and "vl" not in model and "4v" not in model:
        return False
    for spec in PROVIDER_CATALOG:
        if spec["base_url"].rstrip("/").lower() == base:
            return bool(spec["supports_vision"])
    return True


def list_vision_clients(headers=None, *, primary_provider: str | None = None, primary_model: str | None = None,
                        secondary_provider: str | None = None, secondary_model: str | None = None,
                        strict_vision_only: bool = False) -> list[tuple[str, OpenAICompatibleClient]]:
    """Build 1 or 2 distinct vision-capable clients for handwritten notes / photo -> LaTeX."""
    headers = headers or {}
    if strict_vision_only and (headers.get("x-llm-mode") == "offline" or primary_provider == "offline"):
        return []
    clients: list[tuple[str, OpenAICompatibleClient]] = []
    seen_keys: set[tuple[str, str]] = set()

    def _try_add(label: str, client: OpenAICompatibleClient | None):
        if client is None:
            return
        if strict_vision_only and not is_vision_capable_client(client):
            return
        sig = (client.base_url.rstrip("/"), client.model)
        if sig in seen_keys:
            return
        client.timeout = 55
        seen_keys.add(sig)
        clients.append((label, client))

    try:
        primary = resolve_study_client(headers, provider_id=primary_provider, model=primary_model)
        if primary:
            _try_add(f"主模型 ({primary.model})", primary)
    except ProviderError:
        pass

    if secondary_provider or secondary_model:
        try:
            # Do not reuse primary BYOK headers if secondary specifies a different server catalog provider
            sec_headers = {} if (secondary_provider and secondary_provider in _CATALOG_BY_ID and _env_key_for_provider(_CATALOG_BY_ID[secondary_provider])) else headers
            sec = resolve_study_client(sec_headers, provider_id=secondary_provider, model=secondary_model)
            if sec:
                _try_add(f"对比模型 ({sec.model})", sec)
        except ProviderError:
            pass

    # If still only 1 client, automatically look for a second distinct vision-capable server provider (e.g. Gemini + OpenAI!)
    if len(clients) < 2:
        for spec in PROVIDER_CATALOG:
            if not spec["supports_vision"] or spec["local"]:
                continue
            key = _env_key_for_provider(spec)
            if not key:
                continue
            sig = (spec["base_url"].rstrip("/"), spec["default_model"])
            if any(c.base_url.rstrip("/") == spec["base_url"].rstrip("/") for _, c in clients):
                continue
            try:
                sec_client = OpenAICompatibleClient(base_url=spec["base_url"], model=spec["default_model"], api_key=key, use_env=False)
                _try_add(f"交叉验证模型 ({spec['label']} · {spec['default_model']})", sec_client)
                break
            except ProviderError:
                continue

    return clients
