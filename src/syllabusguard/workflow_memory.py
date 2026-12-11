"""Procedural memory. Only catalog identifiers cross the induction boundary."""
from dataclasses import asdict, dataclass, replace
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from threading import RLock
from typing import Literal, get_args

from .schemas import ACTIONS, Discipline


@dataclass(frozen=True)
class WorkflowRecipe:
    id: str
    name_en: str
    name_zh: str
    description_en: str
    description_zh: str
    discipline: str
    source: Literal["seeded", "online_induced"]
    tool_sequence: tuple[str, ...]
    parameterized_steps_en: tuple[str, ...]
    parameterized_steps_zh: tuple[str, ...]
    uses: int
    created_at: str


POLICY = "inspect_effective_policy"
BRIDGE = "lookup_bilingual_concept"
PROBE = "check_mastery_and_evsi"
OFFICE = "draft_office_hours_question"
CAMPUS = "lookup_campus_support"

# Each recorded tool has reviewed instructions in both languages. Trace facts and
# arguments are deliberately absent, including for recognized tools.
TOOL_STEPS = {
    POLICY: ("Check which actions the syllabus permits for [ASSESSMENT_TYPE].",
             "核对课程大纲针对 [ASSESSMENT_TYPE] 允许的辅助方式。"),
    BRIDGE: ("Bridge [CONCEPT] and its notation in [DISCIPLINE] using the chosen language mode.",
             "按所选语言模式对照 [DISCIPLINE] 中 [CONCEPT] 的术语与记号。"),
    PROBE: ("Read the EM-BKT estimate for [CONCEPT] and compare feasible probes by EVSI.",
            "查看 [CONCEPT] 的 EM-BKT 掌握度估计，按 EVSI 比较可行的诊断问题。"),
    OFFICE: ("Frame an office hours question around the learner’s attempted step and sticking assumption in [CONCEPT].",
             "围绕学生在 [CONCEPT] 中已尝试的步骤和卡住的假设，拟一个答疑问题。"),
    CAMPUS: ("Look up the campus Honor Code resource for [ASSESSMENT_TYPE] when available.",
             "如有相应资源，查阅适用于 [ASSESSMENT_TYPE] 的校园学术诚信守则。"),
}
CHECKPOINT = ("Ask one permitted question about [CONCEPT] and include a checkpoint in the study sheet.",
              "就 [CONCEPT] 提出一个获准的问题，并在学习单中加入自测检查点。")
CLARIFY = ("When the rule for [ASSESSMENT_TYPE] is silent or conflicting, abstain and draft a three-sentence instructor email.",
           "若 [ASSESSMENT_TYPE] 的规定缺失或相互冲突，暂缓辅导并拟一封三句话的教师澄清邮件。")
DIAGNOSTIC = ("Select the highest-value feasible concept check and prepare a targeted review sheet for [CONCEPT].",
              "选择价值最高的可行概念检查，为 [CONCEPT] 制作针对性复习单。")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _seeds():
    specs = [
        ("policy_first_socratic_bridge", "Policy-first concept bridge", "大纲优先的概念桥接",
         "Connect notation to a Socratic checkpoint and study sheet.", "从记号对照出发，生成引导问题与学习单。",
         (POLICY, BRIDGE), (TOOL_STEPS[POLICY], TOOL_STEPS[BRIDGE], CHECKPOINT)),
        ("ambiguous_policy_clarification", "Clarify an ambiguous syllabus", "澄清不明确的大纲规定",
         "Resolve uncertainty with an instructor and the campus Honor Code.", "借助教师澄清与校园学术诚信守则核实规定。",
         (POLICY, CAMPUS), (TOOL_STEPS[POLICY], CLARIFY, TOOL_STEPS[CAMPUS])),
        ("diagnostic_evsi_mastery_loop", "Choose the next concept check", "选择下一道概念检查题",
         "Use mastery and probe value to focus review.", "依据掌握度与诊断价值确定复习重点。",
         (POLICY, PROBE), (TOOL_STEPS[POLICY], TOOL_STEPS[PROBE], DIAGNOSTIC)),
        ("office_hours_preparation", "Prepare for office hours", "准备答疑提问",
         "Turn an attempted step into a question for a TA or professor.", "把已尝试的步骤整理成向助教或教师提出的问题。",
         (POLICY, OFFICE), (TOOL_STEPS[POLICY], TOOL_STEPS[OFFICE])),
    ]
    for key, en, zh, desc, zh_desc, tools, steps in specs:
        en_steps, zh_steps = zip(*steps)
        yield WorkflowRecipe("wf_" + key, en, zh, desc, zh_desc, "any", "seeded", tools,
                             en_steps, zh_steps, 0, _now())


def _intent(message):
    query = message.casefold()
    for tool, terms in (
        (OFFICE, ("office hours", "office hour", "ask my ta", "答疑", "问助教")),
        (CAMPUS, ("campus", "honor code", "校园", "诚信守则")),
        (PROBE, ("diagnostic", "mastery", "evsi", "bkt", "concept check", "quiz me", "掌握度", "诊断", "自测")),
    ):
        if any(term in query for term in terms):
            return tool
    return BRIDGE


class WorkflowMemory:
    def __init__(self, store=None):
        self._lock = RLock()
        self._store = store
        self._recipes = {r.id: r for r in _seeds()}
        self._refresh()

    def _refresh(self):
        if self._store is None:
            return
        recipes = {k: r for k, r in self._recipes.items() if r.source == "seeded"}
        for payload in self._store.load_workflows():
            for field in ("tool_sequence", "parameterized_steps_en", "parameterized_steps_zh"):
                payload[field] = tuple(payload[field])
            recipe = WorkflowRecipe(**payload)
            recipes[recipe.id] = recipe
        self._recipes = recipes

    @contextmanager
    def _edit(self):
        with self._lock:
            if self._store is None:
                yield
            else:
                with self._store.transaction():
                    self._refresh()
                    yield

    def list(self):
        with self._lock:
            self._refresh()
            return list(self._recipes.values())

    def get(self, workflow_id):
        with self._lock:
            self._refresh()
            return self._recipes[workflow_id]

    def delete(self, workflow_id):
        with self._edit():
            if self._recipes[workflow_id].source == "seeded":
                raise ValueError("Seeded workflows cannot be deleted.")
            if self._store is not None:
                self._store.delete_workflow(workflow_id)
            del self._recipes[workflow_id]

    def retrieve(self, message, discipline, decision, top_k=2):
        if decision == "abstain":
            return [self.get("wf_ambiguous_policy_clarification")][:max(0, top_k)]
        if decision != "allow":
            return []
        intent = _intent(message)
        candidates = [r for r in self.list() if r.id != "wf_ambiguous_policy_clarification"
                      and r.discipline in ("any", discipline or "general")]

        def relevance(r):
            # Prefer a route for this intent, then local experience. Extra office or
            # campus steps are unhelpful on an ordinary concept question.
            extra = len(({OFFICE, CAMPUS} & set(r.tool_sequence)) - {intent})
            return (int(intent in r.tool_sequence) - extra, r.discipline != "any",
                    r.tool_sequence[-1] == intent, -len(r.tool_sequence), r.uses)

        return sorted(candidates, key=relevance, reverse=True)[:max(0, top_k)]

    def record_use(self, workflow):
        with self._edit():
            if workflow and (current := self._recipes.get(workflow.id)):
                updated = replace(current, uses=current.uses + 1)
                if self._store is not None and updated.source == "online_induced":
                    self._store.save_workflow(asdict(updated))
                self._recipes[current.id] = updated
                return self._recipes[current.id]
            return workflow

    def induce_from_turn(self, discipline, decision, action, tool_trace, *, counted_id=None):
        """Return a newly learned recipe once. A matching successful route counts as a use."""
        if decision != "allow" or action not in ACTIONS or not tool_trace:
            return None
        if any(t.get("permitted") is not True or t.get("name") not in TOOL_STEPS for t in tool_trace):
            return None
        sequence = tuple(t["name"] for t in tool_trace)
        if len(set(sequence)) < 2:
            return None
        discipline = discipline if discipline in get_args(Discipline) else "general"
        signature = "|".join((discipline, *sequence))
        key = "wf_learned_" + sha256(signature.encode()).hexdigest()[:20]
        with self._edit():
            match = self._recipes.get(key) or next((r for r in self._recipes.values()
                if r.source == "seeded" and r.id != "wf_ambiguous_policy_clarification"
                and r.tool_sequence == sequence), None)
            if match:
                if match.id != counted_id:
                    self.record_use(match)
                return None
            learned = [r for r in self._recipes.values() if r.source == "online_induced"]
            oldest = min(learned, key=lambda r: (r.uses, r.created_at, r.id)) if len(learned) >= 20 else None
            steps = [TOOL_STEPS[name] for name in sequence] + [CHECKPOINT]
            en, zh = zip(*steps)
            names = {POLICY: ("Policy", "大纲核对"), BRIDGE: ("Notation", "记号对照"),
                     PROBE: ("Concept check", "概念诊断"), OFFICE: ("Office hours", "答疑准备"),
                     CAMPUS: ("Campus support", "校园资源")}
            recipe = WorkflowRecipe(key, " → ".join(names[t][0] for t in sequence),
                " → ".join(names[t][1] for t in sequence), "Reuse this tool sequence for [CONCEPT] in [DISCIPLINE].",
                "在 [DISCIPLINE] 的 [CONCEPT] 辅导中复用这组工具。", discipline, "online_induced",
                sequence, en, zh, 1, _now())
            if self._store is not None:
                if oldest:
                    self._store.delete_workflow(oldest.id)
                self._store.save_workflow(asdict(recipe))
            if oldest:
                del self._recipes[oldest.id]
            self._recipes[key] = recipe
            return recipe


def export_skill_markdown(workflow):
    # Agent function names and stdio MCP tools are distinct interfaces.
    mcp = {POLICY: "Read effective actions with `parse_syllabus_policy`.",
           BRIDGE: "Use `lookup_bilingual_glossary` only for permitted fields and the selected language mode.",
           PROBE: "Use `select_evsi_probe` with this session and concept.",
           OFFICE: "Use `draft_office_hours_or_clarification` with this session.",
           CAMPUS: "Read the matched Honor Code link from the local school pack (REST: GET /api/school-packs)."}
    lines = ["---", "name: " + workflow.id.replace("_", "-"),
             "description: " + json.dumps(workflow.description_en, ensure_ascii=False), "---", "",
             "# " + workflow.name_en, "", "## Workflow", "",
             "Bind [DISCIPLINE], [CONCEPT] and [ASSESSMENT_TYPE] to the current session.",
             "Follow the monitor's ruling, language mode and disclosure obligations on every turn.", ""]
    lines += [f"{i}. {step}" for i, step in enumerate(workflow.parameterized_steps_en, 1)]
    lines += ["", "## MCP tool sequence", "",
              "Start with `evaluate_monitor_turn` and keep the returned session ID. On deny, stop.",
              "On abstain, offer the returned clarification draft and pause academic help.", ""]
    lines += [f"{i}. `{tool}` — {mcp[tool]}" for i, tool in enumerate(workflow.tool_sequence, 1)]
    return "\n".join(lines) + "\n"
