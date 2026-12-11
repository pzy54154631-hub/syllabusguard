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


class OpenAICompatibleClient:
    """Request-scoped client. A caller-selected destination never inherits a server key."""
    def __init__(self, base_url=None, model=None, api_key=None, *, use_env=True,
                 max_retries=2, retry_delay_base=0.25):
        if type(max_retries) is not int or not 0 <= max_retries <= 5 or not 0 <= retry_delay_base <= 10:
            raise ProviderSettingsError("Invalid retry settings.")
        self.max_retries = max_retries
        self.retry_delay_base = retry_delay_base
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
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=25) as client:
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
            if not isinstance(content, str) or not isinstance(calls, list):
                raise ValueError
            model = data.get("model", self.model)
            if (not isinstance(model, str) or not MODEL_ID.fullmatch(model)
                    or self.api_key and self.api_key in model):
                model = self.model
            usage = data.get("usage") or {}
            if not isinstance(usage, dict):
                raise ValueError
            return LLMMessage(content, calls, model, usage)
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
