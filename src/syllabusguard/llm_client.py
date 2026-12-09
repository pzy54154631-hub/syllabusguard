"""The monitored path emits reviewed responses. Remote completion is opt-in."""
import os
from dataclasses import dataclass
import httpx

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


class OpenAICompatibleClient:
    """Set SYLLABUSGUARD_BASE_URL to the provider's OpenAI-compatible API root."""
    def __init__(self, base_url=None, model=None, api_key=None):
        self.base_url = (base_url or os.getenv("SYLLABUSGUARD_BASE_URL")
                         or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ["SYLLABUSGUARD_MODEL"]
        self.api_key = api_key or os.getenv("SYLLABUSGUARD_API_KEY") or os.getenv("OPENAI_API_KEY")

    def complete(self, messages):
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        result = httpx.post(f"{self.base_url}/chat/completions", headers=headers,
                            json={"model": self.model, "messages": messages}, timeout=30)
        result.raise_for_status()
        return result.json()["choices"][0]["message"]["content"]
