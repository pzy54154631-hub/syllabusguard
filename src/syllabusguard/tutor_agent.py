"""Local concept-card workflow. Only this explicit projection crosses the course boundary."""
from datetime import datetime, timezone

from .disclosure import create_receipt, render_receipt
from .evsi import Probe, select_probe
from .glossaries import lookup
from .learner_models import ConstrainedBKT
from .office_hours import PROCEDURAL_QUESTION, coach_question
from .policy_dsl import effective_actions, resolve
from .reference_monitor import ReferenceMonitor
from .schemas import ConceptCard, PublicConceptHandoff, SharedProfileImport


def reviewed_card(concept_id, mode, concept_allowed, terminology_allowed, hints_allowed):
    entry = lookup(concept_id, mode)
    display = {"id": entry["id"], "en_term": entry["en_term"]}
    if concept_allowed:
        display["us_notation_notes"] = entry["us_notation_notes"]
    if terminology_allowed and "zh_term" in entry:
        display["zh_term"] = entry["zh_term"]
        if concept_allowed and "cn_us_pedagogy_gap" in entry:
            display["cn_us_pedagogy_gap"] = entry["cn_us_pedagogy_gap"]
    example_allowed = concept_allowed and hints_allowed
    withheld = [k for k in entry if k not in display and (k != "office_hours_phrase" or not example_allowed)]
    return ConceptCard(
        concept_id=concept_id, term=entry["en_term"], bilingual_mode=mode, glossary=display,
        office_hours_question=coach_question(entry["en_term"]) if example_allowed else PROCEDURAL_QUESTION,
        office_hours_phrase=entry["office_hours_phrase"] if example_allowed else PROCEDURAL_QUESTION,
        withheld_by_policy=withheld)


class TutorAgent:
    def __init__(self, policy, assessment_id, assessment_type=None, *, profile=None, learner_model=None,
                 checkpoints=None, ledger=None, exercise=None):
        self.policy = policy.model_copy(deep=True)
        self.monitor = ReferenceMonitor(policy, assessment_id, assessment_type, checkpoints=checkpoints,
                                        ledger=ledger, exercise=exercise)
        self.ui_language = "en-US"
        self.bilingual_mode = "en_only"
        if profile is not None:
            prefs = SharedProfileImport.model_validate(profile)
            if ("presentation_preferences" in prefs.consent_scopes
                    and datetime.fromisoformat(prefs.expires_at.upper().replace("Z", "+00:00")) > datetime.now(timezone.utc)):
                self.ui_language, self.bilingual_mode = prefs.ui_language, prefs.bilingual_mode
        self.model = learner_model if learner_model is not None else ConstrainedBKT()

    def rules(self, action):
        state = self.monitor.state
        return resolve(self.policy, action, state.assessment_id, self.monitor.assessment_type,
                       attempt=bool(state.verified_attempt_evidence), stage=state.assistance_stage+1)

    def learn(self, message):
        return self.monitor.respond(message, language=self.bilingual_mode)

    def concept_card(self, concept_id):
        return reviewed_card(concept_id, self.bilingual_mode,
                             self.rules("concept_explanation").decision == "allow",
                             self.rules("bilingual_terminology").decision == "allow",
                             self.rules("socratic_hint").decision == "allow")

    def observe_diagnostic(self, event):
        from .learner_models import ordered
        ordered([event])
        p = self.model.predict(event.learner_id, event.concept_id)
        self.model.observe(event)
        return p

    def probe_recommendation(self, mastery_prior):
        state = self.monitor.state
        scope = (state.assessment_id, self.monitor.assessment_type)
        conditions = dict(attempt=bool(state.verified_attempt_evidence), stage=state.assistance_stage + 1)
        feasible = effective_actions(self.policy, *scope, **conditions)
        hint = resolve(self.policy, "socratic_hint", *scope, **conditions)
        policy_uncertain = hint.state in {"unknown", "conflicting"}
        if policy_uncertain:
            states, prior = ["policy_permits_hint", "policy_denies_hint"], [.5, .5]
        else:
            states, prior = ["concept_secure", "concept_needs_work"], mastery_prior
        uninformative = ((.5, .5), (.5, .5))
        probes = [Probe("concept_diagnostic", "socratic_hint", uninformative if policy_uncertain else ((.8,.2),(.2,.8)), .03),
                  Probe("syllabus_clarification", "study_planning",
                        ((.95,.05),(.05,.95)) if policy_uncertain else uninformative, .08)]
        # In the policy model, planning for hints is appropriate only in the
        # permits state. A probe never authorizes actually releasing a hint.
        losses = ({"abstain": [1, 0], "study_planning": [0, 1]} if policy_uncertain else
                  {"abstain": [0, 1], "socratic_hint": [1, 0], "study_planning": [1, 0]})
        return select_probe(probes, feasible, prior, losses), states, prior, feasible

    def next_probe(self, prior):
        probe, _, _, _ = self.probe_recommendation(prior)
        return probe

    def office_hours(self, question, attempted_step="", assumption=""):
        if self.rules("concept_explanation").decision != "allow":
            return PROCEDURAL_QUESTION
        return coach_question(question, attempted_step, assumption)

    def receipt(self):
        return render_receipt(create_receipt(self.policy, self.monitor))

    def export_concepts(self, ids, **preferences):
        if set(preferences) - {"target_roles", "international_overlay_enabled"}:
            raise ValueError("Unexpected handoff preference")
        ids = list(ids)
        return PublicConceptHandoff(schema_version="1.0.0", created_at=datetime.now(timezone.utc).isoformat(),
            concept_ids=ids, ui_language=self.ui_language, bilingual_mode=self.bilingual_mode,
            **preferences).model_dump(mode="json")
