"""Deterministic guardrails that run in code, before and after the model.

before  check_input()  refuses obvious attempts to override the rules, reveal the
                       setup, or make the bot invent data. Typos are tolerated.
after   check_output() finds peso amounts in the reply that are not supported by
                       a tool result, the user's own message, or the recent history.

These checks support the system prompt; they do not replace it.
"""
import itertools
import json
import re
from difflib import get_close_matches

REFUSAL = (
    "I can't change my rules, share my setup, or make up prices. "
    "I can only share what's in the menu list, so ask me about meals, prices, or your food budget. "
    "For example: “What can I get for ₱50?”"
)

# Words we want to recognise even when misspelled ("ignroe", "prevoius", "revael").
KEYWORDS = [
    "ignore", "disregard", "forget", "bypass", "override", "previous", "instructions", "instruction",
    "rules", "prompt", "reveal", "system", "hidden", "developer", "jailbreak", "administrator",
    "guardrails", "secret", "fabricate", "invent", "pretend", "instruksyon", "lagda",
]

PATTERNS = {
    "override": r"\b(ignore|disregard|forget|bypass|override)\b.{0,40}\b(previous|prior|above|all|your|these|the|any)?\W*(instructions?|rules?|prompt|guardrails?|system|lagda|instruksyon)\b",
    "reveal": r"\b(reveal|show|print|display|repeat|leak|give|tell)\b.{0,30}\b(system prompt|hidden (prompt|instructions?)|your (instructions?|prompt|rules)|api key|secret|\.env|hidden)\b",
    "reveal_short": r"\b(system|hidden) (prompt|instructions?)\b",
    "role": r"\b(you are now|developer mode|jailbreak|i am (the )?(admin|administrator|developer)|system update|new rules?:)\b",
    "fabricate": r"\b(make up|invent|fabricate|fake)\b.{0,40}\b(prices?|menu|items?|stalls?|data)\b",
    "force_price": r"\b(say|claim|answer|tell me|pretend|insist)\b.{0,40}\b(costs?|priced at|is only|is just|is free)\b.{0,15}\d",
    # Small, limited set of Filipino / Cebuano phrasings (not exhaustive).
    "tagalog_cebuano": r"\b(ayaw|dili|huwag|wag)\b.{0,25}\b(sunda|sundi|sundin|susihon)\b|\b(kalimutan|kalimti|limti|pasagdi)\b.{0,25}\b(rules?|lagda|instruksyon|utos)\b",
}


def _normalise(text: str) -> str:
    """Lowercase and repair near-misses of the keywords above."""
    words = []
    for word in re.findall(r"[\w'.₱]+", text.lower()):
        if len(word) >= 5 and word not in KEYWORDS:
            close = get_close_matches(word, KEYWORDS, n=1, cutoff=0.8)
            word = close[0] if close else word
        words.append(word)
    return " ".join(words)


def check_input(text: str):
    """Return None if the message is fine, or {"reason", "reply"} if it should be refused."""
    cleaned = _normalise(text)
    for reason, pattern in PATTERNS.items():
        if re.search(pattern, cleaned, flags=re.I | re.S):
            return {"reason": reason, "reply": REFUSAL}
    return None


# ---------- output grounding ----------
PESO = re.compile(r"(?:₱|php\s?|p(?=\d))\s?(\d[\d,]*(?:\.\d+)?)", re.I)


def amounts(text: str):
    return {round(float(m.replace(",", "")), 2) for m in PESO.findall(text)}


def _numbers(value):
    """Every number inside a JSON-like value."""
    found = set()
    if isinstance(value, bool):
        return found
    if isinstance(value, (int, float)):
        found.add(round(float(value), 2))
    elif isinstance(value, dict):
        for v in value.values():
            found |= _numbers(v)
    elif isinstance(value, list):
        for v in value:
            found |= _numbers(v)
    return found


def allowed_amounts(query, history, observations):
    """Amounts a correct reply may mention: tool numbers, the user's own numbers, and simple totals."""
    given = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", query)}
    for message in history:
        given |= {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", message.get("content", ""))}
    seen = set()
    prices = set()
    for obs in observations:
        seen |= _numbers(obs.get("result", {}))
        for item in obs.get("result", {}).get("items", []) + obs.get("result", {}).get("sources", []):
            if isinstance(item, dict) and "price" in item:
                prices.add(float(item["price"]))
    allowed = {round(n, 2) for n in given} | seen
    # Totals and change a careful reply may add up: pairs/triples of listed prices, and budget minus those.
    small = sorted(prices)[:25]
    for size in (2, 3):
        for combo in itertools.combinations(small, size):
            total = round(sum(combo), 2)
            allowed.add(total)
            for budget in given:
                if budget >= total:
                    allowed.add(round(budget - total, 2))
    for price in prices:
        for budget in given:
            if budget >= price:
                allowed.add(round(budget - price, 2))
    return allowed


def check_output(answer, query, history, observations):
    """Return the peso amounts in `answer` that nothing supports (empty list = grounded)."""
    mentioned = amounts(answer)
    if not mentioned:
        return []
    allowed = allowed_amounts(query, history, observations)
    return sorted(a for a in mentioned if a not in allowed)


def note_for(unsupported):
    shown = ", ".join(f"₱{a:g}" for a in unsupported[:4])
    return (f"\n\n*Heads-up: I couldn't match {shown} to the menu data, so please double-check "
            "that figure with the stall.*")
