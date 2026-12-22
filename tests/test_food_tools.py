import unittest

from tools.food_tools import (MENU, calculate_budget, compare_stalls, find_meals, rank_by_price)


class DataTests(unittest.TestCase):
    def test_dataset_loaded(self):
        self.assertEqual(len(MENU), 132)

    def test_one_id_per_stall(self):
        ids = {}
        for m in MENU:
            ids.setdefault(m["stall"], set()).add(m["stall_id"])
        self.assertTrue(all(len(v) == 1 for v in ids.values()), ids)
        self.assertEqual(ids["Pink Macchiato"], {"PM01"})

    def test_known_typo_is_fixed_but_raw_kept(self):
        tea = [m for m in MENU if m["raw_menu"].startswith("Iced Tead")]
        self.assertTrue(tea)
        self.assertTrue(all(m["menu"].startswith("Iced Tea (") for m in tea))


class FindMealsTests(unittest.TestCase):
    def test_budget_filter(self):
        result = find_meals(50)
        self.assertEqual(result["status"], "ok")
        self.assertTrue(all(item["price"] <= 50 for item in result["items"]))

    def test_any_category_is_balanced_not_all_drinks(self):
        # Regression: the 10 cheapest items under ₱50 used to be 8 drinks and 2 snacks, no meals.
        cats = {item["category"] for item in find_meals(50)["items"]}
        self.assertEqual(cats, {"Meal", "Snack", "Drink"})

    def test_meal_category_returns_only_meals(self):
        result = find_meals(50, "Meal")
        self.assertTrue(result["items"])
        self.assertTrue(all(i["category"] == "Meal" for i in result["items"]))
        self.assertEqual(result["count"], sum(1 for m in MENU if m["category"] == "Meal" and m["price"] <= 50))

    def test_reports_total_and_shown(self):
        result = find_meals(50, limit=5)
        self.assertEqual(result["shown"], 5)
        self.assertGreater(result["count"], result["shown"])

    def test_nothing_affordable_is_no_match_with_cheapest_hint(self):
        result = find_meals(5)
        self.assertEqual(result["status"], "no_match")
        self.assertEqual(result["cheapest_listed"]["price"], min(m["price"] for m in MENU))

    def test_invalid_budget(self):
        self.assertEqual(find_meals(0)["status"], "error")


class CompareTests(unittest.TestCase):
    def test_sorted_cheapest_first(self):
        prices = [i["price"] for i in compare_stalls("burger")["items"]]
        self.assertEqual(prices, sorted(prices))

    def test_plural_matches_singular(self):
        # Regression: "burgers" used to return 0 results while "burger" returned 8.
        self.assertEqual(compare_stalls("burgers")["count"], compare_stalls("burger")["count"])
        self.assertGreater(compare_stalls("burgers")["count"], 0)

    def test_no_match_is_reported_not_ok(self):
        result = compare_stalls("unicorn mooncake")
        self.assertEqual(result["status"], "no_match")

    def test_typo_gets_suggestion(self):
        self.assertEqual(compare_stalls("bugger")["did_you_mean"], {"bugger": "burger"})


class RankTests(unittest.TestCase):
    def test_most_expensive_meal(self):
        top = rank_by_price("highest", "Meal")["items"][0]["price"]
        self.assertEqual(top, max(m["price"] for m in MENU if m["category"] == "Meal"))

    def test_cheapest_overall(self):
        low = rank_by_price("lowest")["items"][0]["price"]
        self.assertEqual(low, min(m["price"] for m in MENU))


class BudgetTests(unittest.TestCase):
    def test_budget_calculation(self):
        result = calculate_budget(300, 3, 2)
        self.assertEqual(result["average_per_meal"], 50)
        self.assertEqual(result["total_meals"], 6)

    def test_sample_day_fits_and_totals_are_computed_in_python(self):
        result = calculate_budget(300, 3, 2)
        day = result["sample_day"]
        self.assertEqual(len(day), 3)
        self.assertTrue(all(m["price"] <= 50 and m["category"] == "Meal" for m in day))
        self.assertEqual(result["sample_day_total"], sum(m["price"] for m in day))
        self.assertLessEqual(result["sample_plan_total_for_all_days"], 300)
        self.assertGreaterEqual(result["left_over_if_plan_repeated"], 0)

    def test_tight_budget_is_honest(self):
        result = calculate_budget(60, 3, 1)   # ₱20 per meal
        self.assertIn(result["status"], {"tight", "ok"})
        if result["status"] == "tight":
            self.assertNotIn("sample_day", result)
            self.assertIn("cheapest_listed_meal", result)

    def test_invalid_input(self):
        self.assertEqual(calculate_budget(-1)["status"], "error")


if __name__ == "__main__":
    unittest.main()
