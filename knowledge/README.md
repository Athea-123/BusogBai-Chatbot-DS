# Knowledge base: Busog Bai menu dataset

**File:** `menu_dataset.csv` — 132 menu records from 8 USTP campus food stalls.
**Columns:** `Stall_ID, Stall, Menu_ID, Menu, Category, Price`.
**Source:** collected by the project team ourselves at the USTP campus stalls (real listed prices, not synthetic), on _[add collection date(s)]_.
**Disclaimer:** this is student-collected data, not an official price list from USTP or the stalls. Prices may be outdated, incomplete or contain collection mistakes.
It is the only verified source; the chatbot has no stock, hours, ingredient, nutrition, allergen or location data.

## Cleaning (done at load time in `tools/food_tools.py`; this CSV is left untouched)
| Issue found | What the code does |
|---|---|
| Pink Macchiato has two Stall_IDs (`PM1`, `PM01`) | IDs are zero-padded so each stall has one ID (`PM01`) |
| `Iced Tead` (typo) | Fixed to `Iced Tea`; the original text is kept in `raw_menu`. **Please confirm with the stall.** |
| Same dish at two prices (e.g. Ala Jcow Donut ₱15 and ₱30, France Bistro) with no size label | Kept as separate records; the model is not allowed to guess which is which |
| Prices stored as text (`₱35.00`) | Peso sign and commas stripped, converted to numbers; rows without a price are skipped |
| Category casing | Normalised to `Meal`, `Snack`, `Drink` |

## How retrieval uses it (`tools/retrieval.py`)
Each record is one passage labelled with its `Menu_ID`. A query is reduced to content words (stop words removed,
plurals folded), matched against dish, stall and category, and returned only if it covers at least half the query's words.
No relevant passage → an empty result, so the chatbot says it is not in the dataset instead of inventing an answer.
