"""Read the packaged community catalog using only published identifiers."""
import json
import sysconfig
from functools import lru_cache
from pathlib import Path

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .schemas import Language

COMMUNITY = Path(__file__).resolve().parents[2] / "community"
if not COMMUNITY.is_dir():
    COMMUNITY = Path(sysconfig.get_path("data")) / "share/syllabusguard/community"


MULTI_MAJOR_FILE = "multi_major_glossary.json"
DISCIPLINES = ("math_ds", "cs_systems", "econ_finance", "bio_chem", "engineering", "general")


@lru_cache
def _catalog(directory):
    books = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((COMMUNITY / directory).glob("*.json"))]
    # Subject books carry `entries`. The multi-major tutoring pack is a separate catalog
    # and never joins the canonical set that defines the public handoff.
    return [b for b in books if "entries" in b] if directory == "glossaries" else books


def concept_ids():
    return frozenset(e["id"] for book in _catalog("glossaries") for e in book["entries"])


def public_concept_ids():
    return concept_ids() | {"hypothesis_testing_power", "svd_conditioning_projection", "gradients_taylor_approximation"}


# The public handoff also registers three cross-topic concepts outside the subject books.
_CROSS_TOPIC = {
    "hypothesis_testing_power": {
        "en_term": "Statistical power", "zh_term": "统计功效",
        "us_notation_notes": "Power is the probability of rejecting the null under a specified alternative.",
        "cn_us_pedagogy_gap": "State the alternative effect size when discussing 检验功效 or power.",
        "office_hours_phrase": "Which alternative should I use when interpreting power?"},
    "svd_conditioning_projection": {
        "en_term": "SVD and conditioning", "zh_term": "奇异值分解与条件数",
        "us_notation_notes": "Singular values describe stretching along orthogonal directions.",
        "cn_us_pedagogy_gap": "Connect 条件数 to sensitivity to perturbations when explaining conditioning.",
        "office_hours_phrase": "How can I tell which singular directions are sensitive to noise?"},
    "gradients_taylor_approximation": {
        "en_term": "First-order Taylor approximation", "zh_term": "一阶泰勒近似",
        "us_notation_notes": "The gradient gives the linear part of the change near the expansion point.",
        "cn_us_pedagogy_gap": "Identify the expansion point explicitly when translating 一阶展开.",
        "office_hours_phrase": "Where does the gradient enter the local approximation?"},
}


@lru_cache
def multi_major():
    """The tutoring-only multi-major pack: disciplines, concepts and open-topic frames."""
    path = COMMUNITY / "glossaries" / MULTI_MAJOR_FILE
    if not path.is_file():
        return {"disciplines": [], "concepts": [], "open_topics": []}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def _major_entries():
    return {entry["id"]: entry for entry in multi_major()["concepts"]}


def major_concept_ids():
    return frozenset(_major_entries())


def tutor_concept_ids():
    """Every concept the tutor can teach. Only `public_concept_ids()` may cross the handoff."""
    return public_concept_ids() | major_concept_ids()


def discipline_of(concept_id):
    if concept_id in _major_entries():
        return _major_entries()[concept_id]["discipline"]
    return "math_ds" if concept_id in public_concept_ids() else None


def major_entry(concept_id):
    """Full reviewed entry (starters, practice check, aliases) for a multi-major concept."""
    from copy import deepcopy
    return deepcopy(_major_entries()[concept_id])


def open_topics():
    from copy import deepcopy
    return deepcopy(multi_major()["open_topics"])


def disciplines():
    from copy import deepcopy
    return deepcopy(multi_major()["disciplines"])


def lookup(concept_id: str, mode: "Language" = "en_only"):
    if mode not in {"en_only", "en_with_zh_glossary", "bilingual_bridge"}:
        raise ValueError("Unknown display mode")
    fields = ["id", "en_term", "us_notation_notes", "office_hours_phrase"]
    if mode != "en_only":
        fields.append("zh_term")
    if mode == "bilingual_bridge":
        fields.append("cn_us_pedagogy_gap")
    if concept_id in _CROSS_TOPIC:
        entry = {"id": concept_id, **_CROSS_TOPIC[concept_id]}
        return {key: entry[key] for key in fields}
    for book in _catalog("glossaries"):
        for entry in book["entries"]:
            if entry["id"] == concept_id:
                return {key: entry[key] for key in fields}
    if concept_id in _major_entries():
        entry = _major_entries()[concept_id]
        return {key: entry[key] for key in fields}
    raise KeyError(concept_id)


def school_pack(school_id):
    from copy import deepcopy
    for pack in _catalog("school_packs"):
        if pack["school_id"] == school_id:
            return deepcopy(pack)
    raise KeyError(school_id)
