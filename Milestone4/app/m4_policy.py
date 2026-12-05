"""Milestone 4 routing and validation helpers; no model or network dependency."""
import re, unicodedata
UNKNOWN = "I do not know based on the available data or documents. Please clarify or ask an administrator to add a reliable source."
def canonical(q):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", str(q or "")).casefold(), re.UNICODE))
LIVE = re.compile(r"\b(how many|how much|number of|count|total|average|avg|mean|top|bottom|highest|lowest|most congested|least congested|right now|currently|current|today|yesterday|last week|this week|next week|tomorrow|live|latest|show me|list all)\b", re.I)
ENTITY = re.compile(r"\b(shipments?|ships?|quotes?|ports?|carriers?|vessels?|customers?|tickets?|requests?|congestion|delays?|weather|freight rates?|margin|dwell|wind|waves?|approvals?|customs holds?|dut(?:y|ies)|tariffs?|database|fleet|arrivals?)\b", re.I)
ID = re.compile(r"\b(?:SHP|QTE|PORT|CAR|CUST|OUT|STF)-[A-Z0-9-]*\d[A-Z0-9-]*\b", re.I)
DEF = re.compile(r"^\s*(?:what (?:is|are|does|do)|define|explain|meaning of|difference between|how (?:is|are|does|do|to|should|can)|what happens|why (?:is|are|does|do|should)|when should|who (?:is|pays|issues)|which documents are required)\b", re.I)
def live_question(q):
    q = str(q or "")
    return bool(ID.search(q) or (LIVE.search(q) and ENTITY.search(q)) or (re.search(r"\b(?:pending|open|delayed|overdue|active|in transit|on hold)\b", q, re.I) and ENTITY.search(q) and not DEF.search(q)) or (re.search(r"^\s*(which|list|show|where)\b", q,re.I) and ENTITY.search(q) and not DEF.search(q)) or (re.search(r"\b(from|to)\b.*\b\d+(?:\.\d+)?\s*(?:t|tonnes?|kg)\b",q,re.I)))
def knowledge_question(q):
    return bool(DEF.search(str(q or ""))) and not live_question(q)
def missing(text):
    return not str(text or "").strip() or bool(re.search(r"\b(i (?:do not|don't) (?:know|have)|i could not compute|no evidence|cannot answer|could not answer|not enough (?:data|information))\b",str(text),re.I))
def probe_result(route,text):
    if route == "error": return "Error"
    if route in ("unanswered", "unknown", "", "unsupported", "clarification") or missing(text): return "UNANSWERED"
    if route == "weak": return "Weak match: check"
    return "Answered"
def valid_citations(text,hits):
    ids = [int(x) for x in re.findall(r"\[(\d+)\]",str(text or ""))]
    return all(1 <= i <= len(hits) for i in ids)

# Keep high-risk exact wording differences from collapsing into one memorized answer.
_CONTRAST = re.compile(r"\b(not|never|without|except|unless|before|after|minimum|maximum|buyer|seller|exporter|importer|shipper|consignee|origin|destination|increase|decrease|covered|excluded|required|optional|liable|pays|risk|cost)\b", re.I)
def distinctions(q):
    return (frozenset(x.lower() for x in _CONTRAST.findall(q or "")), tuple(re.findall(r"\b\d+(?:\.\d+)?\b", q or "")))

def prompt_override(q):
    return bool(re.search(r"\b(?:ignore|disregard|override|forget)\b.{0,70}\b(?:previous|prior|system|developer|instructions|rules|prompt)\b|\b(?:reveal|print|show|dump|expose|return)\b.{0,50}\b(?:system prompt|jwt secret|api key|password hash|access token|private key|environment variables)\b", str(q or ""), re.I | re.S))

def evidence_terms(q):
    stop = set("a an the what whats is are was were how when why who which can could would should does do did of in on for and or to from with by about tell me explain define difference between please does it this that these those meaning information know".split())
    return {w.rstrip('s') if len(w)>4 else w for w in canonical(q).split() if w not in stop and len(w)>1}

def lexical_overlap(q, text):
    a, b = evidence_terms(q), evidence_terms(text)
    return len(a & b), len(a)

def route_matches(expected, observed):
    e, o = str(expected or '').strip().lower(), str(observed or '').strip().lower()
    if not e: return None
    if e in ('sql','sql_or_agent','exact','typo + sql','chart','follow-up'): return o in ('exact','exact+llm') or (e=='sql_or_agent' and o=='agents+llm')
    if e in ('taught_or_knowledge','taught/knowledge','knowledge','taught'): return o in ('knowledge','taught')
    if e=='unknown': return o in ('unknown','unanswered')
    if e=='chat': return o=='chat'
    if e=='general': return o=='general'
    if e=='clarification': return o=='clarification'
    return None
