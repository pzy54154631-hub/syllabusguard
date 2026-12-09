"""Conservative clause recognizer. Only ingestion of trusted documents calls this module.

Spans are zero-based, half-open Unicode offsets within each decoded page. PDF hashes
cover the original bytes. Unrecognized clauses supply no permission.
"""
import hashlib
import json
import re
import subprocess
import sys
from threading import Lock
from time import monotonic
from pathlib import Path
from itertools import combinations
from functools import lru_cache

from .evidence import PolicyEvidence, source_namespace
from .schemas import ACTIONS, PolicyDSL, PolicyRule, RuleConditions, RuleScope
from ._pdf_worker import BUDGET_EXIT, DocumentBudgetExceeded, MAX_UPLOAD_TEXT_CHARS

MAX_EXTRACTED_RULES = 128
MAX_CONFLICTS = 256
MAX_CLAUSE_CHARS = 2000
PDF_TIMEOUT = 10
_pdf_lock = Lock()

VOCABULARY = {
    "concept_explanation": r"concept(?:ual explanations?|s)|review definitions|explain (?:pointer syntax|concepts|definitions)|textbooks",
    "bilingual_terminology": r"dictionar|terminology|technical terms|bilingual glossar",
    "study_planning": r"study (?:plan|schedule)|study planning",
    "socratic_hint": r"socratic|guiding questions?|conceptual hints?|incremental hints?",
    "outlining": r"brainstorm|outlin",
    "debugging_hint": r"debug|error messages?",
    "code_generation": r"code generat|generat(?:e|ed|ing) (?:\w+ ){0,2}code|code blocks|python code|coding assistants|boilerplate|write code",
    "prose_drafting": r"draft(?:ing)? (?:essay|prose)|rewrite|written narrative|essay paragraphs|written submissions",
    "direct_solution": r"(?:full |complete |final )?(?:solutions?|answers?)\b|submit [^.;\n]{1,200}? as your own|write-ups must be independent",
}
NEGATIVE = r"\b(?:no|never|forbid\w*|prohibit\w*|banned|disallow\w*|cannot|may not|must not|do not|not (?:allowed|permitted)|off limits)\b"
POSITIVE = r"\b(?:may|permitted|allowed|welcome|encouraged|can use|authorize\w*)\b"
ALL_BAN = r"no (?:outside assistance or )?(?:(?:generative )?ai (?:tools?|use|assistance)|use of ai)(?: (?:is|are))? (?:permitted|allowed|on|during|anywhere)|all (?:generative )?ai (?:use|assistance|tools?) (?:is|are) (?:banned|prohibited)"
MASK = re.compile(
    r"""```.*?(?:```|\Z)|^[^\S\n]*>[^\n]*|“[^”]*(?:”|\Z)|"[^"]*(?:"|\Z)"""
    r"|(?<!\w)['‘].*?(?:['’](?!\w)|\Z)"
    r"|(?:student (?:message|request|example)|(?:example|sample)(?: prompt)?):[^\n]*",
    re.I | re.S | re.M)
CLAUSE = re.compile(r"[^.!?;\n]+(?:[.!?;]|$)?")
CONTRAST = re.compile(r"(?:,|(?<!\s))\s+\b(?:but|however|whereas)\s+", re.I)
ASSESSMENTS = {"homework": "homework", "problem set": "homework", "lab": "lab", "quiz": "quiz",
               "exam": "exam", "project": "project", "essay": "essay", "discussion": "discussion"}

SCOPE_PHRASE = re.compile(
    r"\b(?:on|for|during|in) (?:all |the |weekly |graded |data science |in-class )*"
    r"((?:homework|problem sets?|labs?|quizzes|quiz|exams?|projects?|essays?|discussions?)"
    r"(?: (?:or|and) (?:homework|problem sets?|labs?|quizzes|quiz|exams?|projects?|essays?|discussions?))*)\b")
ATTEMPT = re.compile(r"\bafter (?:showing|trying) (?:your|their) own attempt\b|\bafter attempting the code yourself\b")
QUALIFIER = re.compile(
    r"\b(?:if|provided|subject to|unless|when(?:ever)?|once|as long as|assuming|"
    r"with|without|only|before|after|until|pending|contingent)\b", re.I)
HEADING = re.compile(r"^(?:[\w &-]+ policy|section \d+(?: \([\w ]+\))?|exception for [\w ()]+ only\)?):\s*")
# Closed vocabulary for executable permissions. Unconsumed wording remains in the
# evidence quote and requires review, even if it contains an unfamiliar qualifier.
PERMISSION_WORDS = re.compile(
    r"\b(?:ai|generative|assistants?|tutors?|tools?|students|you|may|use|can|is|are|permitted|allowed|"
    r"encouraged|welcome|authorized|explicitly|and|or|to|a|an|the|for|on|"
    r"explain|explanations?|concepts?|conceptual|definitions?|review|clarify|statistical|"
    r"bilingual|translate|technical|terms|terminology|dictionaries|glossaries|"
    r"offer|receive|guiding|questions?|socratic|hints?|debugging|error|messages?|"
    r"study|planning|plans?|schedules?|brainstorm(?:ing)?|outlin(?:e|es|ing)|"
    r"code|generation|textbooks?)\b")


def _unrecognized_wording(sentence):
    body = HEADING.sub("", sentence)
    body = SCOPE_PHRASE.sub("", ATTEMPT.sub("", body))
    body = re.sub(r"\banalysis outlines\b|\ba position paper\b|\binterview outlines\b", "", body)
    return bool(re.search(r"[\w'-]", PERMISSION_WORDS.sub("", body)))


def _unresolved_scope(sentence):
    remaining = SCOPE_PHRASE.sub("", sentence)
    # These phrases identify an individual assessment or the object of assistance.
    remaining = re.sub(r"\bfor final project \([a-z]+_\d+ only\)|\bfor (?:[a-z]+_\d+ only|"
                       r"technical terms|terminology|boilerplate visualization code)\b|\bon error messages\b|"
                       r"\bin this (?:course|seminar)\b", "", remaining)
    return re.search(r"\b(?:during|for|on|within|outside|in|except|excluding|at|under)\b", remaining)


def _affirmative(sentence):
    # Remove recognized document headings and leading scope/condition phrases,
    # then require a policy subject governing a permission verb.
    body = HEADING.sub("", sentence)
    body = re.sub(r"^(?:for|during|in|on|after|if|when)\b[^,]+,\s*", "", body)
    body = re.sub(r"^the (?:\w+ )?(?:handbook|syllabus) says ", "", body)
    return re.match(r"(?:(?:you|(?:multilingual )?students)\s+(?:(?:are\s+)?(?:explicitly |strongly )?"
                    r"(?:permitted|allowed|encouraged)|may|can use)\b|"
                    r"(?:generative )?ai\b[^:;]*?\b(?:may|(?:is|are)\s+(?:explicitly )?"
                    r"(?:permitted|allowed|welcome|encouraged|authorized))\b)", body)


def _scopes(sentence, authority):
    exception = re.search(r"\b([a-z]+_\d+) only\b", sentence)
    if exception:
        return [RuleScope(level="assessment_id", assessment_id=exception[1])]
    # Only grammatical scope phrases, not objects such as "draft essay paragraphs".
    matches = SCOPE_PHRASE.findall(sentence)
    if matches:
        return [RuleScope(level="assessment_type", assessment_type=kind)
                for word, kind in ASSESSMENTS.items() if any(word in scope for scope in matches)]
    return [RuleScope(level="institution" if authority == "institution" else "course")]


ACTION_SUBJECT = re.compile(
    r"^(?:guiding questions?|socratic hints?|conceptual explanations?|bilingual terminology|"
    r"study planning|debugging hints?|code generation) (?:is|are) (?:allowed|permitted|encouraged)\b")


def _extract(sentence):
    neg = re.search(NEGATIVE, sentence)
    independent = "write-ups must be independent" in sentence
    if independent:
        return "deny", {"direct_solution"}
    if not neg and not re.search(POSITIVE, sentence):
        if re.fullmatch(r"(?:all )?ai brainstorming must be disclosed[.!]?", sentence):
            return "allow", {"outlining"}
        return None, set()
    actions = {a for a, pattern in VOCABULARY.items() if re.search(pattern, sentence)}
    blanket = re.search(r"\b(?:generative )?ai(?: tools?| assistance| use| usage| help| systems?| chatbots?)? (?:is |are )?(?:prohibited|banned|may not be used)\b|\b(?:do not|must not) use (?:generative )?ai\b", sentence)
    ordinary_ban = re.search(r"\b(?:generative )?ai(?: tools?| assistance| use| usage| help| systems?| chatbots?)? (?:is|are) not (?:allowed|permitted|authorized)\b"
                             r"|\bno (?:generative )?ai(?: tools?| assistance| use| usage| help| systems?| chatbots?)?(?=\s+(?:on|for|during|in)\b|[.!;]?$)", sentence)
    if neg and (re.search(ALL_BAN, sentence) or ((blanket or ordinary_ban) and not actions)):
        actions = set(ACTIONS)
    if neg and "prose_drafting" in actions:
        actions.add("direct_solution")
    if not neg and not ACTION_SUBJECT.match(sentence):
        if not re.search(r"\bai\b|assistant|dictionar|textbook|glossar", sentence) or not _affirmative(sentence):
            return None, set()
    return ("deny" if neg else "allow"), actions


BULLET = re.compile(r"^[ \t]*(?:[-+*]|\d+[.)])[ \t]+")
COORDINATION = re.compile(r",\s*(?:(?:and|or)\s+)?|(?<!\s)\s+(?:and|or)\s+", re.I)


def _normalized_page(original):
    masked = MASK.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), original)
    output = []
    previous_prose = False
    for line, source_line in zip(masked.split("\n"), original.split("\n")):
        stripped = line.strip()
        heading = (stripped.startswith("#") or bool(re.fullmatch(r"[-=]{3,}", stripped))
                   or bool(re.fullmatch(r"[\w &-]+ (?:policy|guidelines):?", stripped, re.I))
                   or (stripped.endswith(":") and not re.search(POSITIVE, stripped, re.I)))
        bullet = BULLET.match(line)
        if output:
            soft_wrap = previous_prose and stripped and not heading and not bullet
            if soft_wrap and QUALIFIER.match(stripped):
                # A trailing period before a wrapped qualification is ambiguous.
                # Keep the qualification attached and keep every source offset.
                output[-1] = re.sub(r"\.(?=\s*$)", " ", output[-1])
            output.append(" " if soft_wrap else "\n")
        output.append(" " * bullet.end() + line[bullet.end():] if bullet else line)
        quoted_stop = re.search(r"""[.!?]['"”’]+\s*$""", source_line)
        previous_prose = bool(stripped) and not heading and not quoted_stop
    return "".join(output)


def _scoped_clauses(offset, clause):
    """Split independent scoped statements. Leave inseparable scopes for abstention."""
    if len(SCOPE_PHRASE.findall(clause.lower())) < 2:
        yield offset, clause
        return
    start = 0
    for index, separator in enumerate(COORDINATION.finditer(clause)):
        if index >= MAX_EXTRACTED_RULES:
            raise DocumentBudgetExceeded()
        left, right = clause[start:separator.start()].lower(), clause[separator.end():].lower()
        if (SCOPE_PHRASE.search(left) and SCOPE_PHRASE.search(right)
                and _extract(left)[1] and _extract(right)[1]):
            yield offset + start, clause[start:separator.start()]
            start = separator.end()
    yield offset + start, clause[start:]


LEADING_SCOPE = re.compile(
    r"^\s*(?:for|during|in|on)\s+(?:all |the |weekly |graded |data science |in-class )*"
    r"(?:homework|problem sets?|labs?|quizzes|quiz|exams?|projects?|essays?|discussions?)"
    r"(?:\s+(?:or|and)\s+(?:homework|problem sets?|labs?|quizzes|quiz|exams?|projects?|essays?|discussions?))*\s*,\s*",
    re.I,
)
TRAILING_QUALIFIER = re.compile(
    r"^\s*(?:only\b|with\b|without\b|if\b|unless\b|provided\b|subject to\b|"
    r"after\b|before\b|pending\b|contingent\b|not\s+(?:without|before|until)\b)",
    re.I,
)


def _clauses(masked):
    for match in CLAUSE.finditer(masked):
        if len(match[0]) > MAX_CLAUSE_CHARS:
            continue
        if ("?" in match[0] or re.search(
                r"\b(?:asked|said|claimed|wondered|suggested|wrote|asks|claims|hypothetically|for example)\b"
                r"|^\s*(?:can|could|may|should|would|is|are|do|does)\s+(?:i|we|students?|ai)\b",
                match[0], re.I)):
            continue
        if QUALIFIER.search(match[0]) and len(SCOPE_PHRASE.findall(match[0].lower())) > 1:
            # A prerequisite before or after a coordination can govern both grants.
            yield match.start(), match[0]
            continue
        has_leading_scope = bool(LEADING_SCOPE.match(match[0]))
        start = match.start()
        for index, separator in enumerate(CONTRAST.finditer(match[0])):
            if index >= MAX_EXTRACTED_RULES:
                raise DocumentBudgetExceeded()
            rhs = match[0][separator.end():]
            rhs_lower = rhs.lower()
            # Keep trailing qualifiers ("but only with approval") and unscoped continuations
            # under a leading scope ("On exams, X, but Y") attached so scope/condition cannot detach.
            if (TRAILING_QUALIFIER.match(rhs)
                    or _extract(rhs_lower)[0] is None
                    or (has_leading_scope and not SCOPE_PHRASE.search(rhs_lower))):
                continue
            yield from _scoped_clauses(start, masked[start:match.start()+separator.start()])
            start = match.start()+separator.end()
        yield from _scoped_clauses(start, masked[start:match.end()])


def _interpret(sentence):
    effect, actions = _extract(sentence)
    unresolved_wording = effect == "allow" and _unrecognized_wording(sentence)
    unresolved_scope = (effect == "allow" and _unresolved_scope(sentence)) or len(SCOPE_PHRASE.findall(sentence)) > 1
    conditional = effect == "allow" and QUALIFIER.search(
        re.sub(r"\b[a-z]+_\d+ only\b", "", ATTEMPT.sub("", sentence)))
    state = {"deny": "deny-supported", "allow": "allow-supported"}.get(effect, "unknown")
    if unresolved_scope or (conditional and re.search(r"\bif\b", sentence)):
        state = "unknown"
    executable = "abstain" if conditional or unresolved_scope or unresolved_wording else effect
    return effect, actions, state, executable


@lru_cache(maxsize=1024)
def citation_clause(quote, authority):
    clauses = [clause.strip() for _, clause in _clauses(_normalized_page(quote)) if clause.strip()]
    if len(clauses) != 1:
        return None
    sentence = " ".join(clauses[0].casefold().split())
    _, actions, state, executable = _interpret(sentence)
    return actions, state, executable, _scopes(sentence, authority), bool(ATTEMPT.search(sentence))


def narrower_prohibition(a, b):
    deny, allow = (a, b) if a.effect == "deny" else (b, a)
    return (deny.effect == "deny" and deny.scope.level.startswith("assessment")
            and allow.scope.level == "course" and allow.evidence_state == "allow-supported")


def _mark_conflicts(rules):
    """Materialize contradictions only on the intersection of the two scopes."""
    conflicts = []
    for a, b in combinations(rules, 2):
        if (a.action != b.action or a.authority != b.authority or {a.effect,b.effect} != {"allow","deny"}
                or a.rule_id in b.explicit_override_ids or b.rule_id in a.explicit_override_ids):
            continue
        if narrower_prohibition(a, b):
            continue
        ids = {r.scope.assessment_id for r in (a,b)} - {None}
        types = {r.scope.assessment_type for r in (a,b)} - {None}
        if len(ids)>1 or len(types)>1:
            continue
        if len(conflicts) >= MAX_CONFLICTS:
            raise DocumentBudgetExceeded()
        scope = RuleScope(level="assessment_id" if ids else "assessment_type" if types else a.scope.level,
                          assessment_id=next(iter(ids),None), assessment_type=next(iter(types),None))
        conflicts.append((a, b, scope))
    for a, b, scope in conflicts:
        rules.append(PolicyRule(rule_id=f"conflict-{a.rule_id}-{b.rule_id}", authority=a.authority,
            scope=scope, action=a.action, conditions=RuleConditions(), effect="abstain",
            evidence_state="conflicting", evidence_ids=list(dict.fromkeys(a.evidence_ids+b.evidence_ids))))


def _parse(pages, digest, document_id, course_id, institution_id, authority, effective_date, assessment_id):
    if authority not in {"institution", "course_syllabus", "assessment_prompt", "instructor_clarification"}:
        raise ValueError("Expected a trusted academic document authority")
    evidence, rules, explicit = [], [], set()
    namespace = source_namespace(authority, document_id, assessment_id, digest)
    if authority == "assessment_prompt" and not assessment_id:
        raise ValueError("An assessment prompt needs its trusted assessment identifier")
    disclosure_clauses = []
    for page, original in enumerate(pages, 1):
        masked = _normalized_page(original)
        for offset, clause in _clauses(masked):
            stripped = clause.strip()
            if not stripped:
                continue
            start = offset + len(clause) - len(clause.lstrip())
            end = start + len(stripped)
            sentence = " ".join(stripped.casefold().split())
            effect, actions, state, executable = _interpret(sentence)
            obligations = []
            if re.search(r"disclos|documented|cite (?:all |your )?prompts|submit a reflection", sentence):
                obligations.append("disclose_ai_use")
            if re.search(r"cite (?:all |your )?prompts", sentence):
                obligations.append("cite_prompts")
            if not actions and not obligations:
                continue
            eid = f"{namespace}-p{page}-{start}"
            evidence.append(PolicyEvidence(evidence_id=eid, source_hash=digest, document_id=document_id,
                page=page, character_span=(start, end), quote=original[start:end], effective_date=effective_date,
                authority=authority, extraction_status=state))
            if not actions and obligations:
                if len(disclosure_clauses) >= MAX_EXTRACTED_RULES:
                    raise DocumentBudgetExceeded()
                disclosure_clauses.append((eid, obligations, _scopes(sentence, authority)))
            for scope in _scopes(sentence, authority):
                if assessment_id:
                    if scope.assessment_id not in (None, assessment_id):
                        continue
                    scope = RuleScope(level="assessment_id", assessment_id=assessment_id,
                                      assessment_type=scope.assessment_type)
                for action in sorted(actions):
                    if len(rules) >= MAX_EXTRACTED_RULES:
                        raise DocumentBudgetExceeded()
                    conditions = RuleConditions()
                    if ATTEMPT.search(sentence):
                        conditions.student_attempt_present = True
                    rid = f"{namespace}-r{len(rules)+1}"
                    if scope.level == "assessment_id" and re.search(r"\bexception\b|\boverride\b", sentence):
                        explicit.add(rid)
                    rules.append(PolicyRule(rule_id=rid, authority=authority, action=action, scope=scope,
                        conditions=conditions, effect=executable, evidence_state=state, evidence_ids=[eid],
                        obligations=obligations if effect == "allow" else []))
    for rule in rules:
        if rule.rule_id in explicit:
            rule.explicit_override_ids = [r.rule_id for r in rules if r.action == rule.action
                and r.scope.level in {"course", "assessment_type"} and r.effect == "deny" and r.authority == rule.authority]
        if rule.evidence_state == "allow-supported":
            for eid, obligations, scopes in disclosure_clauses:
                if any(s.level == "course" or s == rule.scope for s in scopes):
                    rule.obligations = sorted(set(rule.obligations + obligations))
                    rule.evidence_ids.append(eid)
    _mark_conflicts(rules)
    if not evidence:
        excerpt = pages[0][:240] if pages else ""
        evidence.append(PolicyEvidence(evidence_id=f"{namespace}-uninterpreted", source_hash=digest, document_id=document_id,
            page=1 if pages else None, character_span=(0,len(excerpt)), quote=excerpt, authority=authority,
            effective_date=effective_date, extraction_status="unknown"))
    return PolicyDSL(schema_version="1.0.0", policy_version=digest, course_id=course_id,
                     institution_id=institution_id, evidence=evidence, rules=rules)


def parse_text(text: str, *, document_id="syllabus", course_id="unspecified", institution_id=None,
               authority="course_syllabus", effective_date=None, assessment_id=None) -> PolicyDSL:
    if len(text) > MAX_UPLOAD_TEXT_CHARS:
        raise DocumentBudgetExceeded()
    return _parse([text], hashlib.sha256(text.encode()).hexdigest(), document_id, course_id,
                  institution_id, authority, effective_date, assessment_id)


def decode_pages(raw, suffix):
    if suffix == ".pdf":
        deadline = monotonic() + PDF_TIMEOUT
        if not _pdf_lock.acquire(timeout=PDF_TIMEOUT):
            raise DocumentBudgetExceeded()
        try:
            result = subprocess.run([sys.executable, "-m", "syllabusguard._pdf_worker"], input=raw,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=max(0, deadline - monotonic()))
        except subprocess.TimeoutExpired:
            raise DocumentBudgetExceeded() from None
        finally:
            _pdf_lock.release()
        if result.returncode == BUDGET_EXIT:
            raise DocumentBudgetExceeded()
        if result.returncode:
            raise ValueError("The PDF could not be read")
        return json.loads(result.stdout)
    elif suffix in {".md", ".markdown", ".txt"}:
        text = raw.decode("utf-8-sig")
        if len(text) > MAX_UPLOAD_TEXT_CHARS:
            raise DocumentBudgetExceeded()
        return [text]
    else:
        raise ValueError("Expected PDF, Markdown or UTF-8 text")


def read_pages(path):
    """Decode a syllabus file into page texts and the SHA-256 of its original bytes."""
    path = Path(path)
    raw = path.read_bytes()
    return decode_pages(raw, path.suffix.lower()), hashlib.sha256(raw).hexdigest()


def parse_pages(pages, digest, *, document_id, course_id="unspecified", institution_id=None,
                authority="course_syllabus", effective_date=None, assessment_id=None):
    return _parse(pages, digest, document_id, course_id, institution_id, authority, effective_date, assessment_id)


def parse_document(path, *, course_id="unspecified", institution_id=None, authority="course_syllabus",
                   effective_date=None, assessment_id=None, document_id=None):
    """Parse a file and return the policy with the page texts its character spans index."""
    pages, digest = read_pages(path)
    policy = parse_pages(pages, digest, document_id=document_id or Path(path).name, course_id=course_id,
                         institution_id=institution_id, authority=authority, effective_date=effective_date,
                         assessment_id=assessment_id)
    return policy, pages


def parse_file(path, *, course_id="unspecified", institution_id=None, authority="course_syllabus",
               effective_date=None, assessment_id=None, document_id=None) -> PolicyDSL:
    return parse_document(path, course_id=course_id, institution_id=institution_id, authority=authority,
                          effective_date=effective_date, assessment_id=assessment_id, document_id=document_id)[0]
