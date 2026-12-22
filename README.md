# Busog Bai: Budget Meal Buddy

Busog Bai (“busog” = full, “bai” = buddy) is a chatbot that helps students find affordable food at USTP campus stalls, compare prices, and plan a food budget.

- **SDG:** SDG 2, Zero Hunger
- **Audience:** Students who buy food from USTP campus stalls
- **Purpose:** A tight budget can mean skipped meals. Busog Bai makes listed stall prices easy to search, compare, and plan around, so students can stretch their money across enough meals.
- **Scope:** Food access and prices only, not nutrition. It is a small educational tool and does not claim to end hunger.

**Data disclaimer:** We collected the menu dataset ourselves by visiting USTP campus stalls one by one. It is real, but it is not an official price list. Prices may be outdated, incomplete, or contain collection mistakes. Always confirm with the stall.

## What it can and cannot do

**Can do:**

- Find menu items within a budget
- Compare one dish across stalls, cheapest first
- Rank the cheapest or most expensive items
- Split a budget across meals and days, with a sample day of real menu items
- Look up what a stall sells
- Reuse details from earlier in the chat, such as your budget

**Cannot do:**

- Give nutrition, calorie, allergen, diet, or medical advice
- Report stock, opening hours, discounts, or stall locations
- Help with anything outside menu prices and basic food budgeting

## Setup

You need Python 3.11 or 3.12 and a DeepSeek API key. Open a terminal in the folder with `main.py`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a file named `.env` in the same folder:

```env
DEEPSEEK_API_KEY=your-key-here
DEEPSEEK_MODEL=deepseek-flash
```

On macOS or Linux, create the environment with `python3` and use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

### Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | Yes | Your DeepSeek API key. Never commit it. |
| `DEEPSEEK_MODEL` | No | Defaults to `deepseek-flash`. |
| `RENDER` | No | Set to `true` on Render so the session cookie is marked secure. |

## Run the chatbot

```powershell
.\.venv\Scripts\python.exe main.py
```

Open `http://127.0.0.1:8000/`. Without a key, the page shows a setup message and chat is switched off.

## Project structure

- `main.py`: connects browser messages to the workflow
- `agent/`: system prompt (`prompt.py`), DeepSeek calls (`controller.py`), LangGraph workflow (`workflow.py`), guards (`guard.py`), and memory (`memory.py`)
- `tools/`: data cleaning and food tools (`food_tools.py`), retrieval (`retrieval.py`), and tool registry (`registry.py`)
- `knowledge/`: menu dataset (`menu_dataset.csv`) and its notes
- `web/`: chat page, styling, and message handling
- `tests/`: automated tests
- `scripts/`: live demo scenarios (`run_demo_tests.py`)
- `docs/`: screenshots and fonts for documentation

## Data and retrieval

- **Source:** Collected in person at USTP campus stalls on December 10, 2026, then compiled and finalized on December 11, 2026. The data is not synthetic.
- **Content:** 132 records from 8 stalls, including stall, menu item, category (`Meal`, `Snack`, `Drink`), and price.
- **Cleaning** (applied at load time; the CSV is not changed):
  - Each stall gets one ID, so `PM1` and `PM01` are merged.
  - The typo “Iced Tead” is corrected to “Iced Tea”.
  - Text prices become numbers, rows without a usable price are skipped, and categories are normalised.
- **Retrieval:** The question is reduced to its content words and matched against dish, stall, and category. A record must match at least half of those words. If some records match all of them, partial matches are dropped. At most 8 records are returned. If nothing matches, the bot says so.

## Tools

| Tool | Example question | Inputs |
| --- | --- | --- |
| `find_affordable_meals` | What can I get under ₱50? | `budget`, `category`, `limit` |
| `rank_menu_by_price` | What is the most expensive meal? | `order`, `category`, `limit` |
| `compare_menu_prices` | Compare burger prices across stalls. | `menu_keyword`, `limit` |
| `calculate_food_budget` | I have ₱300 for 3 meals a day for 2 days. | `budget`, `meals_per_day`, `days` |
| `search_menu_knowledge` | What does Roy’s Siomai sell? | `query`, `limit` |

## Workflow, memory, and guardrails

`guard_in → decide ⇄ tool → check_out`

- **`guard_in`:** Refuses obvious attempts to override instructions, reveal the prompt, or invent data, before any model call.
- **`decide`:** DeepSeek sees the question, recent history, and tool results, then answers or requests one tool. There are at most 4 decisions per message.
- **`tool`:** Validates the arguments, runs the tool, and returns the result to `decide`.
- **`check_out`:** Adds a warning if a peso amount is not supported by tool results or the conversation.

The system prompt also keeps the bot on menu prices and budgeting. Memory holds up to 10 recent messages per browser session. It resets after one hour idle, on server restart, or when you press **New chat**. Refused messages are not stored.

## Testing

Automated tests (55 tests, no API key needed):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
```powershell
.\.venv\Scripts\python.exe scripts/run_demo_tests.py
```

## Known limitations

- Prices are a manually collected snapshot and may be outdated.
- Retrieval is keyword-based, so unusual wording can miss. It returns at most 8 records, even if the bot offers to show more.
- The price warning can appear on an example budget, such as “under ₱50”.
- The bot may describe a mixed-category list as the “cheapest” items.
- It may say an item is not sold at any stall when it is only missing from our dataset.
- Some dishes appear twice at different prices without a size label.
- The override guard is pattern-based and can be bypassed by other wording.
- The price check cannot tell whether a price belongs to the right item.
- Memory is kept only in server memory.
- API balance, rate limits, or a Render cold start can slow or interrupt a demo. There is no per-user message limit.
- Tool choice and wording can vary between runs.

## Deployment on Render

Put `main.py` and `requirements.txt` at the repository root. Make sure `.gitignore` lists `.env` before pushing. Create a Python web service on Render and connect the repository.

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `python -m uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment variables:** `DEEPSEEK_API_KEY`, `RENDER=true`, and optionally `DEEPSEEK_MODEL`

## Links

- **Repository:** https://github.com/Athea-123/BUSOGBAI_CHATBOT
- **Live app:** add your Render link here after deployment

## Team contributions and credits

- **Athea Jane Budlong:** Implemented the core backend code, agent tools, and guardrails, and ran automated and live testing.
- **Jynobelle Margareth Jacobo:** Gathered and compiled the menu dataset and designed the user interface.

Built as a pair project from the DS314 starter repository. We added the identity and prompt, the dataset and its cleaning, retrieval, five tools, input and output guards, the redesigned interface, tests, and documentation. Built with FastAPI, LangGraph, LangChain DeepSeek, Pydantic, and `python-dotenv`, using the DeepSeek API.