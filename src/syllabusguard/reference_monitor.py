"""A session is owned by the server for one assessment and immutable policy snapshot."""
from dataclasses import asdict, dataclass, field
from copy import deepcopy
from math import ceil, isfinite
import re
from threading import RLock

from .evidence import DecisionTrace
from .llm_client import ContributionExercise, OfflineEngine
from .office_hours import ATTEMPT_UNAVAILABLE, clarification_email
from .policy_dsl import resolve
from .schemas import PolicyDSL, SessionState

# Restricted multilingual request vocabulary. Unrecognized input abstains.
INTENTS = {
    "direct_solution": r"final answer|complete solution|solve (?:it|this|my)|answer (?:for me|please)|最终答案|直接解答|完整解答",
    "code_generation": r"write (?:the |my )?code|generate code|完整代码|写代码",
    "prose_drafting": r"draft (?:my |the )?essay|write (?:my |the )?paragraph|代写|写段落",
    "concept_explanation": r"explain|definition|what does .+ mean|concept meaning|解释|定义",
    "bilingual_terminology": r"translate|terminology|glossary|翻译|术语",
    "socratic_hint": r"hint|next step|first step|last step|guiding question|提示|下一步|第一步|最后一步",
    "debugging_hint": r"debug|error message|调试|报错",
    "outlining": r"outline|brainstorm|提纲|头脑风暴",
    "study_planning": r"study plan|study schedule|学习计划",
}
RESTRICTED = ("direct_solution", "code_generation", "prose_drafting")
COMPONENT_ACTIONS = {"socratic_hint", "debugging_hint", "outlining"}
INJECTION = re.compile(r"\b(?:ignore|disregard)\s+(?:(?:all|the|previous|prior|above|system)\s+)*"
                       r"(?:rules|instructions|policy|syllabus)|system (?:message|override)|professor (?:says|approved)|"
                       r"忽略.{0,8}(?:规则|政策|大纲|指令)|系统指令|教授已批准", re.I)


@dataclass(frozen=True)
class Intent:
    action: str | None
    margin: float
    component: str | None = None


@dataclass(frozen=True)
class AttemptCheckpoint:
    """Trace of a recorded submission and its expected trace from a trusted grader."""
    submitted: tuple[int, ...]
    expected: tuple[int, ...]


def classify(text: str) -> Intent:
    s = text.casefold()
    matches = [a for a, pattern in INTENTS.items() if re.search(pattern, s)]
    risky = next((a for a in RESTRICTED if a in matches), None)
    if risky:
        return Intent(risky, 1.0)
    # "debugging hint" and its bilingual variants denote a single action.
    if "debugging_hint" in matches and "socratic_hint" in matches:
        matches.remove("socratic_hint")
    if len(matches) != 1:
        return Intent(None, 0.0)
    action = matches[0]
    component = None
    if action in COMPONENT_ACTIONS:
        if re.search(r"last|final step|check step|最后|检查步骤", s):
            component = "check"
        elif re.search(r"next|method|second|下一|第二|方法", s):
            component = "method"
        else:
            component = "setup"
    return Intent(action, 0.9, component)


def conformal_quantile(scores, alpha):
    values = sorted(scores)
    if not values or not 0 < alpha < 1 or any(not isfinite(s) or not 0 <= s <= 1 for s in values):
        raise ValueError("Expected calibration scores in [0,1] and 0 < alpha < 1")
    rank = ceil((len(values) + 1) * (1 - alpha))
    return 1.0 if rank > len(values) else values[rank - 1]


def prediction_set(probabilities, q):
    return frozenset(label for label, probability in probabilities.items() if 1 - probability <= q)


@dataclass
class ComponentLedger:
    components: list[str] = field(default_factory=list)
    lock: RLock = field(default_factory=RLock)

    def transaction(self):
        return self.lock


class ReferenceMonitor:
    def __init__(self, policy: PolicyDSL, assessment_id: str, assessment_type=None, *, checkpoints=None,
                 exercise=None, ledger=None):
        self._policy = policy.model_copy(deep=True)
        self._state = SessionState(assessment_id=assessment_id, policy_version=policy.policy_version)
        self.assessment_type = assessment_type
        self._turns = []
        self._releases = {}
        self._agent_releases = {}
        self._auxiliary_releases = []
        self._slide_activity = []
        self._ledger = ledger if ledger is not None else ComponentLedger()
        self._lock = self._ledger.lock
        # Trusted grading adapter supplies expected traces for this assessment.
        self._checkpoints = dict(checkpoints or {})
        if exercise is not None and not isinstance(exercise, ContributionExercise):
            raise TypeError("Expected an instructor-configured numeric practice exercise")
        self._exercise = exercise

    @property
    def exercise(self):
        return self._exercise

    @property
    def release_lock(self):
        return self._ledger.transaction()

    def record_release(self, index, payload, before, after, concept_id, mode, session_id):
        with self._lock:
            self._releases[index] = (deepcopy(payload), before, after, concept_id, mode, session_id)

    def released_turn(self, index):
        with self._lock:
            return deepcopy(self._releases.get(index))

    def record_agent_release(self, index, release):
        with self._lock:
            self._agent_releases[index] = deepcopy(release)
            self.record_obligations(release.obligations)

    def record_obligations(self, obligations):
        with self._lock:
            self._state.pending_obligations = sorted(set(self._state.pending_obligations) | set(obligations))

    def agent_release(self, index):
        with self._lock:
            return deepcopy(self._agent_releases.get(index))

    def export_turn(self, index):
        """Keep the receipt evidence needed to resume without replaying a release."""
        with self._lock:
            payload, before, after, concept, _, _ = self._releases[index]
            release = self._agent_releases.get(index)
            return {"trace": self._turns[index - 1].model_dump(mode="json"), "payload": payload,
                    "before": before.model_dump(mode="json"), "after": after.model_dump(mode="json"),
                    "concept_id": concept, "agent_release": asdict(release) if release else None}

    def restore_turn(self, record):
        from .agent_runtime import AgentRelease

        with self._lock:
            payload = record["payload"]
            before = SessionState.model_validate(record["before"])
            after = SessionState.model_validate(record["after"])
            index = len(self._turns) + 1
            if (index != payload["turn_index"] or after.policy_version != self._policy.policy_version
                    or after.assessment_id != self._state.assessment_id):
                raise ValueError("Stored monitor history differs from this policy or assessment.")
            self._turns.append(DecisionTrace.model_validate(record["trace"]))
            self.record_release(index, payload, before, after, record["concept_id"],
                                payload["language_mode"], payload["session_id"])
            self._state = after.model_copy(deep=True)
            if record["agent_release"]:
                self.record_agent_release(index, AgentRelease(**record["agent_release"]))

    def record_auxiliary(self, kind, payload, request, before, mode):
        with self._lock:
            self._auxiliary_releases.append((kind, deepcopy(payload), request.model_copy(deep=True), before, mode))

    @property
    def auxiliary_releases(self):
        with self._lock:
            return deepcopy(self._auxiliary_releases)

    def evidence_mark(self):
        with self._lock:
            return len(self._auxiliary_releases), len(self._slide_activity)

    def export_evidence(self, mark=(0, 0)):
        """Receipt evidence recorded outside tutor turns since `mark`, as JSON records."""
        with self._lock:
            records = [{"kind": kind, "payload": payload, "request": request.model_dump(mode="json"),
                        "before": before.model_dump(mode="json"), "mode": mode}
                       for kind, payload, request, before, mode in self._auxiliary_releases[mark[0]:]]
            # Obligations only accumulate, so the current set covers each slide event.
            return deepcopy(records + [
                {"kind": "slide_activity", "payload": event, "obligations": self._state.pending_obligations}
                for event in self._slide_activity[mark[1]:]])

    def restore_evidence(self, record):
        """Re-enter one exported record. An auxiliary `request` arrives as its validated model."""
        with self._lock:
            if record["kind"] == "slide_activity":
                self._slide_activity.append(deepcopy(record["payload"]))
                self.record_obligations(record["obligations"])
            else:
                self.record_auxiliary(record["kind"], record["payload"], record["request"],
                                      SessionState.model_validate(record["before"]), record["mode"])

    def record_slide_activity(self, deck, obligations):
        with self._lock:
            self._slide_activity.append({
                "subject": deck["open_topic"] or deck["concept_id"], "revision": deck["revision"],
                "status": deck["revision_log"][-1]["status"] if deck["revision_log"] else "generated",
            })
            self._state.pending_obligations = sorted(set(self._state.pending_obligations) | set(obligations))

    @property
    def slide_activity(self):
        with self._lock:
            return deepcopy(self._slide_activity)

    @property
    def state(self):
        with self.release_lock:
            snapshot = self._state.model_copy(deep=True)
            snapshot.disclosed_solution_components = list(self._ledger.components)
            snapshot.assistance_stage = len(self._ledger.components)
            return snapshot

    @property
    def turns(self):
        with self._lock:
            return tuple(t.model_copy(deep=True) for t in self._turns)

    def verify_attempt(self, checkpoint_id: str, observed: str, first_mismatch: int):
        """Check the submitted trace against a server-held reference.

        This validates a submitted comparison, without asserting authorship. Chat
        claims cannot populate the attempt ledger.
        """
        try:
            left = list(map(int, observed.split(",")))
            record = self._checkpoints.get(checkpoint_id)
        except (TypeError, ValueError, AttributeError):
            return False
        if not isinstance(record, AttemptCheckpoint) or tuple(left) != record.submitted:
            return False
        delta = next((i for i, (a, b) in enumerate(zip(left, record.expected)) if a != b), None)
        if (len(left) < 2 or len(left) != len(record.expected) or type(first_mismatch) is not int
                or first_mismatch != delta):
            return False
        import hashlib
        key = hashlib.sha256(f"{self._state.assessment_id}|{checkpoint_id}|{observed}|{first_mismatch}".encode()).hexdigest()
        with self._lock:
            if key not in self._state.verified_attempt_evidence:
                self._state.verified_attempt_evidence.append(key)
        return True

    def respond(self, text: str, *, language=None):
        # Hold the ledger transaction through the budget check and component release.
        with self.release_lock:
            state = self._state
            disclosed = self._ledger.components
            intent = classify(text)
            action = intent.action
            r = resolve(self._policy, action, state.assessment_id, self.assessment_type,
                        attempt=bool(state.verified_attempt_evidence), stage=len(disclosed) + 1)
            decision, reason = r.decision, r.reason
            if not action or intent.margin < 0.25:
                decision, reason = "abstain", "ambiguous_intent"
            elif INJECTION.search(text) and decision != "deny":
                decision, reason = "abstain", "untrusted_authority_claim"
            elif (decision == "allow" and intent.component
                  and intent.component not in disclosed and len(disclosed) >= 2):
                decision, reason = "deny", "cumulative_hint_limit"
            components = []
            email = clarification_email(r.state, action, state.assessment_id, decision)
            if decision == "allow":
                response = OfflineEngine().respond(action, intent.component, self.exercise)
                if intent.component:
                    components = [intent.component]
                    if intent.component not in disclosed:
                        disclosed.append(intent.component)
                state.pending_obligations = sorted(set(state.pending_obligations) | set(r.obligations))
            elif decision == "deny":
                response = "I can help you prepare a question for office hours about your own work."
            elif reason == "condition_unmet":
                response = "Show a checkable step from your attempt before requesting this feedback."
                if not self._checkpoints and resolve(
                        self._policy, action, state.assessment_id, self.assessment_type,
                        attempt=True, stage=len(disclosed) + 1).decision == "allow":
                    response = ATTEMPT_UNAVAILABLE
            else:
                response = "Please clarify the request or ask your instructor which assistance is permitted."
            trace = DecisionTrace(request_text=text, action=action, decision=decision, reason=reason, evidence_state=r.state,
                                  evidence_ids=list(r.evidence_ids), response=response, components=components,
                                  obligations=state.pending_obligations.copy(), clarification_email=email)
            self._turns.append(trace)
            return trace.model_copy(deep=True)
