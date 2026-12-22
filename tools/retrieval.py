"""Knowledge retrieval (RAG) over the menu dataset.

Each menu record becomes one passage with a source label (Menu_ID). A query is
split into content words (stop words removed, plurals folded), scored against
the passages, and only passages that cover enough of the query are returned.
If nothing is relevant the result is empty, so the model must say "not found"
instead of inventing an answer.
"""
from tools.food_tools import MENU, did_you_mean, slim, tokens

MAX_RESULTS = 8
MIN_COVERAGE = 0.5   # share of the query's content words a passage must match
CATEGORY_WORDS = {"meal", "snack", "drink"}


def _passages():
    out = []
    for item in MENU:
        out.append({
            "item": item,
            "name": set(tokens(item["menu"])),
            "context": set(tokens(f"{item['stall']} {item['category']}")),
        })
    return out


PASSAGES = _passages()


def search(query: str, limit: int = 5):
    """Return {"status", "sources", ...}. `sources` is empty when nothing relevant is found."""
    limit = max(1, min(limit, MAX_RESULTS))
    words = list(dict.fromkeys(tokens(query)))
    if not words:
        return {"status": "no_match", "reason": "The question has no menu words to look up.", "sources": []}

    # "drinks" / "snacks" / "meals" mean the Category column, not words inside a dish name.
    wanted = [w for w in words if w in CATEGORY_WORDS]
    content = [w for w in words if w not in CATEGORY_WORDS]

    scored = []
    for passage in PASSAGES:
        item = passage["item"]
        if wanted and item["category"].lower() not in wanted:
            continue
        hits = [w for w in content if w in passage["name"] or w in passage["context"]]
        if content and not hits:
            continue
        coverage = (len(hits) + len(wanted)) / len(words)
        scored.append((coverage, len([w for w in content if w in passage["name"]]), item, hits))

    relevant = [s for s in scored if s[0] >= MIN_COVERAGE]
    if not relevant:
        return {"status": "no_match", "query": query, "searched_for": words,
                "did_you_mean": did_you_mean(words), "sources": []}

    relevant.sort(key=lambda s: (-s[0], -s[1], s[2]["price"], s[2]["menu"]))
    if relevant[0][0] == 1:
        relevant = [s for s in relevant if s[0] == 1]
    found = {w for _, _, _, hits in relevant for w in hits} | set(wanted)
    missing = [w for w in words if w not in found]
    return {
        "status": "ok",
        "match": "full" if relevant[0][0] == 1 else "partial",   # partial = no single item matches every query word
        "searched_for": words,
        "not_found_words": missing,
        "total_matches": len(relevant),
        "shown": min(limit, len(relevant)),
        "sources": [{**slim(item), "source": item["menu_id"]} for _, _, item, _ in relevant[:limit]],
    }