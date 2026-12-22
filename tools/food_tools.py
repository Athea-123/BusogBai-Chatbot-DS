"""Menu data loading, cleaning, and the deterministic food tools for Busog Bai.

Every number the chatbot reports comes from these functions (Python does the
math, the model only explains the result).
"""
import csv
import re
from itertools import cycle
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parents[1] / "knowledge" / "menu_dataset.csv"

# Cleaning applied at load time. The raw CSV is never modified.
#  - Stall IDs: "PM1" and "PM01" both label Pink Macchiato; use one ID per stall.
#  - Menu typos: explicit, reviewed fixes only (the original text is kept in `raw_menu`).
MENU_FIXES = {"Iced Tead": "Iced Tea"}
CATEGORIES = ("Meal", "Snack", "Drink")


def _clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip()
    for wrong, right in MENU_FIXES.items():
        name = name.replace(wrong, right)
    return name


def _normal_id(value: str) -> str:
    match = re.fullmatch(r"([A-Za-z]+)0*(\d+)", value.strip())
    return f"{match.group(1).upper()}{int(match.group(2)):02d}" if match else value.strip()


def _size(name: str) -> str:
    match = re.search(r"\(([^)]*)\)\s*$", name)
    return match.group(1).strip() if match else ""


def load_menu():
    rows, stall_ids = [], {}
    with DATA_FILE.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            price_text = str(row.get("Price", "")).replace("₱", "").replace(",", "").strip()
            match = re.search(r"\d+(?:\.\d+)?", price_text)
            if not match:
                continue  # skip rows without a usable price
            stall = re.sub(r"\s+", " ", row.get("Stall", "")).strip()
            raw_name = row.get("Menu", "").strip()
            name = _clean_name(raw_name)
            # One ID per stall: "PM1" and "PM01" are padded to the same form.
            stall_id = stall_ids.setdefault(stall, _normal_id(row.get("Stall_ID", "")))
            rows.append({
                "stall_id": stall_id,
                "stall": stall,
                "menu_id": row.get("Menu_ID", "").strip(),
                "menu": name,
                "raw_menu": raw_name,
                "size": _size(name),
                "category": row.get("Category", "").strip().title(),
                "price": float(match.group()),
            })
    return rows


MENU = load_menu()


def slim(item):
    """The small record the model sees."""
    return {"menu": item["menu"], "stall": item["stall"], "category": item["category"], "price": item["price"]}


def _by_category(items):
    return {c: sum(1 for m in items if m["category"] == c) for c in CATEGORIES if any(m["category"] == c for m in items)}


# ---------- text matching shared with retrieval ----------
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "of", "in", "on", "at", "to", "for", "and", "or", "me", "my", "i", "you",
    "do", "does", "can", "could", "what", "which", "who", "how", "much", "many", "any", "there", "have", "has", "got",
    "get", "show", "list", "tell", "give", "find", "want", "need", "please", "with", "about", "from", "some", "all",
    "best", "good", "cheap", "cheaper", "cheapest", "price", "prices", "priced", "cost", "costs", "menu", "menus",
    "food", "foods", "item", "items", "stall", "stalls", "sell", "sells", "selling", "available", "listed", "it",
    "under", "below", "than", "less", "more", "most", "least", "your", "that", "this", "these", "those", "one",
    "ones", "offer", "offers", "eat", "buy", "order", "much", "pesos", "peso",
}


def stem(word: str) -> str:
    word = word.lower()
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "shes", "sses", "xes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokens(text: str):
    """Lowercase word stems, without stop words and one-letter fragments."""
    return [stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1 and t not in STOPWORDS]


def vocabulary():
    vocab = set()
    for item in MENU:
        vocab.update(tokens(f"{item['menu']} {item['stall']}"))
    return vocab


def did_you_mean(words):
    """Suggest dataset words for misspelled query words."""
    from difflib import get_close_matches
    vocab, hints = vocabulary(), {}
    for word in words:
        if word not in vocab:
            close = get_close_matches(word, vocab, n=1, cutoff=0.75)
            if close:
                hints[word] = close[0]
    return hints


# ---------- tools ----------
def find_meals(budget: float, category: str = "Any", limit: int = 10):
    """Items at or below a budget. With category Any, results are balanced across Meal/Snack/Drink."""
    if budget <= 0:
        return {"status": "error", "message": "Budget must be greater than zero."}
    limit = max(1, min(limit, 20))
    pool = [m for m in MENU if m["price"] <= budget and (category.lower() == "any" or m["category"].lower() == category.lower())]
    if not pool:
        cheapest = min((m for m in MENU if category.lower() == "any" or m["category"].lower() == category.lower()),
                       key=lambda m: m["price"], default=None)
        return {"status": "no_match", "budget": budget, "category": category,
                "cheapest_listed": slim(cheapest) if cheapest else None}
    pool.sort(key=lambda x: (x["price"], x["stall"], x["menu"]))
    if category.lower() == "any":
        groups = {c: [m for m in pool if m["category"] == c] for c in CATEGORIES}
        picked, queues = [], [iter(v) for v in groups.values() if v]
        while len(picked) < limit and queues:
            for queue in list(queues):
                item = next(queue, None)
                if item is None:
                    queues.remove(queue)
                elif len(picked) < limit:
                    picked.append(item)
        picked.sort(key=lambda x: (x["price"], x["stall"], x["menu"]))
    else:
        picked = pool[:limit]
    return {"status": "ok", "budget": budget, "category": category, "count": len(pool),
            "shown": len(picked), "count_by_category": _by_category(pool),
            "order": "cheapest first" if category.lower() != "any" else "mix of categories, cheapest first",
            "items": [slim(m) for m in picked]}


def rank_by_price(order: str = "highest", category: str = "Any", limit: int = 5):
    """Rank the whole menu by price, so "most expensive" and "cheapest" are exact."""
    matches = [m for m in MENU if category.lower() == "any" or m["category"].lower() == category.lower()]
    if not matches:
        return {"status": "no_match", "items": []}
    direction = -1 if order == "highest" else 1
    matches.sort(key=lambda x: (direction * x["price"], x["stall"], x["menu"]))
    items = matches[:max(1, min(limit, 15))]
    cutoff = items[-1]["price"]
    return {"status": "ok", "order": order, "category": category, "total_matching": len(matches),
            "items": [slim(m) for m in items],
            "more_at_same_price_as_last": sum(1 for m in matches[len(items):] if m["price"] == cutoff)}


def compare_stalls(menu_keyword: str, limit: int = 15):
    """Every dish whose name contains all the keyword's words, cheapest first."""
    words = tokens(menu_keyword)
    if not words:
        return {"status": "error", "message": "Please provide a food name or keyword."}
    matches = [m for m in MENU if all(w in set(tokens(m["menu"])) for w in words)]
    if not matches:
        return {"status": "no_match", "keyword": menu_keyword, "did_you_mean": did_you_mean(words)}
    matches.sort(key=lambda x: (x["price"], x["stall"], x["menu"]))
    shown = matches[:max(1, min(limit, 20))]
    return {"status": "ok", "keyword": menu_keyword, "count": len(matches), "shown": len(shown),
            "stalls_with_match": len({m["stall"] for m in matches}), "items": [slim(m) for m in shown]}


def _sample_day(per_meal: float, meals_per_day: int):
    """Pick one day of meals, each at or below the per-meal amount, spread across stalls."""
    meals = sorted((m for m in MENU if m["category"] == "Meal" and m["price"] <= per_meal),
                   key=lambda m: (-m["price"], m["stall"], m["menu"]))
    day, stalls, names = [], set(), set()
    for strict in (True, False):  # first prefer new stalls, then relax
        for item in meals:
            if len(day) == meals_per_day:
                break
            if item["menu"] in names or (strict and item["stall"] in stalls):
                continue
            day.append(item); stalls.add(item["stall"]); names.add(item["menu"])
    return day


def calculate_budget(budget: float, meals_per_day: int = 3, days: int = 1):
    if budget < 0 or meals_per_day < 1 or days < 1:
        return {"status": "error", "message": "Enter a non-negative budget and positive meal/day values."}
    total_meals = meals_per_day * days
    per_meal = round(budget / total_meals, 2)
    options = [m for m in MENU if m["price"] <= per_meal]
    result = {"status": "ok", "budget": budget, "meals_per_day": meals_per_day, "days": days,
              "total_meals": total_meals, "average_per_meal": per_meal,
              "daily_budget": round(budget / days, 2),
              "listed_items_within_per_meal": _by_category(options)}
    day = _sample_day(per_meal, meals_per_day)
    if len(day) == meals_per_day:
        day_total = round(sum(m["price"] for m in day), 2)
        result.update({"sample_day": [slim(m) for m in day], "sample_day_total": day_total,
                       "sample_plan_total_for_all_days": round(day_total * days, 2),
                       "left_over_if_plan_repeated": round(budget - day_total * days, 2)})
    else:
        cheapest = min((m for m in MENU if m["category"] == "Meal"), key=lambda m: m["price"])
        result.update({"status": "tight",
                       "note": "Fewer listed meals fit this per-meal amount than meals planned.",
                       "cheapest_listed_meal": slim(cheapest),
                       "snacks_or_drinks_within_per_meal": [slim(m) for m in sorted(
                           (m for m in options if m["category"] != "Meal"), key=lambda m: -m["price"])[:5]]})
    result["note"] = result.get("note", "A sample from the dataset, not a guarantee that items are in stock.")
    return result
