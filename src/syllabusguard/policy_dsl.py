"""Interpret a trusted policy separately from the fixed product action ceiling."""
from dataclasses import dataclass
from hashlib import sha256
import re
from .schemas import ACTIONS, MISSING, Action, Assessment, PolicyDSL
from .evidence import Effect, State, source_namespace
from .policy_parser import citation_clause, narrower_prohibition

PRODUCT_CHARTER = ACTIONS - {"direct_solution", "code_generation", "prose_drafting"}


@dataclass(frozen=True)
class Resolution:
    state: State
    decision: Effect
    evidence_ids: tuple[str, ...]
    obligations: tuple[str, ...]
    reason: str


def _layer(rule):
    if rule.authority == "institution" or rule.scope.level == "institution":
        return "institution"
    if rule.scope.level.startswith("assessment"):
        return "assessment"
    return "course"


def _matches(rule, assessment_id, assessment_type):
    scope = rule.scope
    if scope.level == "assessment_id" and not scope.assessment_id:
        return False
    if scope.level == "assessment_type" and not scope.assessment_type:
        return False
    return (scope.assessment_id in (None, assessment_id)
            and scope.assessment_type in (None, assessment_type))


def _conditions_met(rule, attempt, stage):
    cond = rule.conditions
    return ((cond.student_attempt_present is MISSING or cond.student_attempt_present == attempt)
            and (cond.max_hint_stage is MISSING or stage <= cond.max_hint_stage))


def _quote_supports(record, rule):
    clause = citation_clause(record.quote, record.authority)
    if clause is None:
        return False
    actions, state, executable, scopes, needs_attempt = clause
    if rule.action not in actions or record.extraction_status != state:
        return False
    if rule.effect == "allow" and (executable != "allow" or
                                    (needs_attempt and rule.conditions.student_attempt_present is not True)):
        return False
    # Document ingestion can additionally narrow a quote to a trusted assessment.
    scope = rule.scope
    document_bound = scope.assessment_id and record.evidence_id.startswith(
        source_namespace(record.authority, record.document_id, scope.assessment_id, record.source_hash) + "-")
    if document_bound:
        scopes = [scope.model_copy(update={"assessment_type": s.assessment_type}) for s in scopes
                  if scope.level == "assessment_id" and s.assessment_id in (None, scope.assessment_id)]
    elif not scope.assessment_id:
        if record.authority == "assessment_prompt":
            return False
        # A generated citation from a document bound to an assessment cannot
        # be promoted back to the broader scope of its freestanding prose.
        if re.fullmatch(r"[0-9a-f]{16}-p\d+-\d+", record.evidence_id):
            unbound = source_namespace(record.authority, record.document_id, None, record.source_hash)
            if not record.evidence_id.startswith(unbound + "-"):
                return False
    if rule.evidence_state == "conflicting":
        return any(s.assessment_id in (None, scope.assessment_id)
                   and s.assessment_type in (None, scope.assessment_type) for s in scopes)
    return scope in scopes


def supported_by_citations(rule, evidence):
    records = [evidence.get(i) for i in rule.evidence_ids]
    if not records or any(e is None or e.authority != rule.authority for e in records):
        return False
    if any(not _quote_supports(e, rule) for e in records if e.extraction_status != "unknown"):
        return False
    statuses = {e.extraction_status for e in records}
    if rule.evidence_state == "conflicting":
        return rule.effect == "abstain" and (
            "conflicting" in statuses or {"allow-supported", "deny-supported"} <= statuses)
    if rule.evidence_state == "unknown":
        return rule.effect == "abstain" and statuses == {"unknown"}
    # Additional obligation-only citations may carry unknown extraction status.
    return (rule.effect in {"abstain", rule.evidence_state.split("-")[0]}
            and rule.evidence_state in statuses and statuses <= {rule.evidence_state, "unknown"})


def resolve(policy: PolicyDSL, action: Action, assessment_id: str = "",
            assessment_type: Assessment | None = None, *, attempt=False, stage=1) -> Resolution:
    """A missing layer is neutral. At least one sourced permission is required."""
    evidence = {e.evidence_id: e for e in policy.evidence}
    relevant = [r for r in policy.rules if r.action == action and r.authority != "product_charter"]
    for r in relevant:
        if ((not assessment_type and r.scope.assessment_type and r.scope.assessment_id in (None, assessment_id))
                or (not assessment_id and r.scope.assessment_id)):
            return Resolution("unknown", "abstain", tuple(r.evidence_ids), (), "missing_assessment_scope")
    rules = [r for r in relevant if _matches(r, assessment_id, assessment_type)]
    if len(evidence) != len(policy.evidence) or any(not supported_by_citations(r, evidence) for r in rules):
        return Resolution("unknown", "abstain", (), (), "unverified_evidence_reference")
    overrides = {target for r in rules if r.scope.level == "assessment_id"
                 and r.authority in {"course_syllabus", "instructor_clarification"}
                 and r.effect in {"allow","abstain"} and r.evidence_state == "allow-supported"
                 and _conditions_met(r, attempt, stage) for target in r.explicit_override_ids}
    rules = [r for r in rules if not (_layer(r) != "institution" and r.scope.level in {"course","assessment_type"}
                                       and r.rule_id in overrides
                                       and r.effect == "deny")]
    active = [r for r in rules if (r.effect != "deny" and not r.explicit_override_ids)
              or _conditions_met(r, attempt, stage)]
    ids = tuple(dict.fromkeys(i for r in active for i in r.evidence_ids))
    obligations = tuple(sorted({o for r in active for o in r.obligations if r.effect == "allow"}))
    states = {r.evidence_state for r in active}
    # Opposing clauses at a single authority conflict. Independent higher-level bans
    # restrict the meet even when a lower authority explicitly permits an action.
    conflicting = any(a.authority == b.authority and not narrower_prohibition(a, b)
                      for a in active if a.evidence_state == "allow-supported"
                      for b in active if b.evidence_state == "deny-supported")
    if "conflicting" in states or conflicting:
        return Resolution("conflicting", "abstain", ids, (), "contradictory_clauses")
    if "deny-supported" in states:
        return Resolution("deny-supported", "deny", ids, (), "policy_prohibition")
    if "allow-supported" not in states or "unknown" in states:
        return Resolution("unknown", "abstain", ids, (), "clarification_needed")
    if action not in PRODUCT_CHARTER:
        return Resolution("allow-supported", "deny", ids, (), "product_charter")
    if any(r.effect == "abstain" for r in active):
        return Resolution("allow-supported", "abstain", ids, (), "unverified_prerequisite")
    for layer in ("institution", "course", "assessment"):
        restrictions = [r for r in active if _layer(r) == layer]
        if restrictions and not any(r.effect == "allow" and _conditions_met(r, attempt, stage)
                                    for r in restrictions):
            return Resolution("allow-supported", "abstain", ids, (), "condition_unmet")
    return Resolution("allow-supported", "allow", ids, obligations, "permitted")


def effective_actions(policy, assessment_id="", assessment_type=None, **conditions):
    return frozenset(a for a in ACTIONS if resolve(policy, a, assessment_id, assessment_type,
                                                   **conditions).decision == "allow")


def compose_policy(*documents: PolicyDSL) -> PolicyDSL:
    """Assemble trusted institutional, course and assessment documents into one snapshot."""
    if not documents:
        raise ValueError("At least one source document is required")
    courses = {p.course_id for p in documents if p.course_id != "unspecified"}
    institutions = {p.institution_id for p in documents if p.institution_id is not None}
    if len(courses)>1 or len(institutions)>1:
        raise ValueError("Policy sources disagree on course or institution")
    evidence = [e.model_copy(deep=True) for p in documents for e in p.evidence]
    rules = [r.model_copy(deep=True) for p in documents for r in p.rules]
    if len({e.evidence_id for e in evidence}) != len(evidence) or len({r.rule_id for r in rules}) != len(rules):
        raise ValueError("Duplicate evidence or rule identifier")
    version = sha256("\n".join(sorted(p.model_dump_json() for p in documents)).encode()).hexdigest()
    return PolicyDSL(schema_version="1.0.0", course_id=next(iter(courses),"unspecified"),
                     institution_id=next(iter(institutions),None), policy_version=version,
                     evidence=evidence, rules=rules)
