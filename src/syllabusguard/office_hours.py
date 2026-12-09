"""Student-editable drafts, with blanks where an attempted step is missing."""

PROCEDURAL_QUESTION = "Which forms of assistance may I use for this assessment?"
ATTEMPT_UNAVAILABLE = ("Trusted attempt verification is unavailable in this standalone deployment. "
                       "Please ask your instructor at Office Hours to verify your attempt and clarify permitted feedback.")


def coach_question(question: str, attempted_step: str = "", assumption: str = "") -> str:
    step = attempted_step.strip() or "[describe the step you tried]"
    assumption = assumption.strip() or "[name the assumption used in that step]"
    return (f'My question concerns “{question.strip()}”. I tried {step}. '
            f'What would let me check whether {assumption} holds here?')


def clarification_email(state, actions, assessment_id, decision):
    if decision != "abstain":
        return None
    context = {"unknown": "I could not find a clear rule", "conflicting": "I found different instructions",
               "allow-supported": "I need to confirm a prerequisite"}.get(state, "I need clarification")
    if isinstance(actions, str) or actions is None:
        actions = [actions or "this type of help"]
    bullets = "\n".join(f"- {action.replace('_', ' ')} for {assessment_id}" for action in actions)
    return (f"Dear Professor,\n\n{context} about the following assistance.\n{bullets}\n\n"
            "Could you clarify which forms of assistance are permitted and how I should document them? "
            "I will wait for your guidance before using this assistance.\n\nThank you")
