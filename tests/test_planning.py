import copy
import itertools
import json
import unittest

from manufacturing.planning import plan


def product(uid, size=63, **kwargs):
    return (
        dict(
            id=uid,
            qty=100,
            material="steel",
            diameter=72,
            height=188,
            target=size,
            gasket=size,
            neck=size,
            lid="screw",
            finish="none",
            accessory="none",
        )
        | kwargs
    )


def bottles():
    small = dict(material="plastic", diameter=66, height=162)
    return [
        product("A", lid="straw", accessory="sleeve"),
        product("B", finish="matte"),
        product("C", lid="flip", finish="powder"),
        product("D", 55, **small, lid="flip", finish="graphic"),
        product("E", 55, **small, finish="logo"),
    ]


def lots(report, step):
    return [r for r in report["batches"] if r["step"] == step]


class TestPlanning(unittest.TestCase):
    def test_order_balance_precedence_and_accounting(self):
        rows = bottles()
        rows[0]["qty"] = 6
        rows[2]["qty"] = 20
        result = plan(rows)
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual([b["quantity"] for b in lots(result, 1)], [126, 200])
        self.assertEqual([b["quantity"] for b in lots(result, 3)], [126, 200])
        self.assertEqual(len(lots(result, 4)), 5)  # same cap style, different port
        self.assertEqual(len(lots(result, 5)), 4)
        self.assertEqual(len(lots(result, 6)), 1)
        self.assertEqual(len(lots(result, 7)), 5)
        self.assertEqual(len(result["bom"]), 5)
        self.assertEqual(result["bom"][0]["quantity"], 6)
        self.assertEqual([x["step"] for x in result["bom"][0]["parts"]], [1, 2, 3, 4, 6])
        policies = result["baseline_batches"] | {"optimized": result["batches"]}
        qty = {p["id"]: p["qty"] for p in rows}
        for key, schedule in policies.items():
            expected = result["comparison"][key]
            for row in schedule:
                self.assertEqual(row["quantity"], sum(qty[x] for x in row["ids"]))
                self.assertAlmostEqual(row["setup_min"], sum(row["charges"].values()))
                self.assertAlmostEqual(row["setup_cost_usd"], 1.5 * row["setup_min"])
            for order in result["bom"]:
                steps = [r["step"] for r in schedule if order["id"] in r["ids"]]
                self.assertEqual(steps, [p["step"] for p in order["parts"]] + [7])
            self.assertEqual(len(schedule), expected["batch_count"])
            self.assertEqual(len(schedule) - 1, expected["changeovers"])
            self.assertEqual(sum(r["setup_min"] for r in schedule), expected["setup_min"])
            self.assertEqual(sum(r["setup_cost_usd"] for r in schedule), expected["setup_cost_usd"])
        summary = result["comparison"]
        self.assertEqual(summary["original"]["setup_min"], 29 * 12)
        self.assertEqual(summary["batched"]["setup_min"], 162)
        self.assertEqual(summary["optimized"]["setup_min"], 159)
        self.assertEqual(summary["optimized"]["setup_cost_usd"], 238.5)

    def test_custom_work_and_different_platforms_never_merged_by_style(self):
        options = dict(finish="logo", accessory="sleeve")
        rows = [product("a", **options), product("b", **options)]
        self.assertEqual(len(lots(plan(rows), 5)), 2)
        for row in rows:
            row["custom_id"] = "common"
        joined = plan(rows)
        self.assertEqual(len(lots(joined, 5)), 1)
        self.assertEqual(len(lots(joined, 6)), 1)
        self.assertEqual(len(lots(joined, 7)), 2)
        rows[0]["height"] += 1
        for step in (1, 2, 5, 6):
            self.assertEqual(len(lots(plan(rows), step)), 2)

    def test_dimensions_within_tolerance_remain_distinct(self):
        rows = [product("a"), product("b", neck=63.1, gasket=62.95)]
        result = plan(rows)
        self.assertEqual(len(lots(result, 1)), 1)
        self.assertEqual(len(lots(result, 2)), 2)
        self.assertEqual(len(lots(result, 3)), 2)
        # Same neck diameter on a different platform seat.
        self.assertEqual(len(lots(plan([product("a"), product("b", 63.05, neck=63)]), 2)), 2)

    def test_optimal_small_stage_by_enumeration(self):
        rows = bottles()
        params = {"style_min": 5.5, "interface_min": 2, "batch_change_min": 0.1}
        result = plan(rows, params)

        def cost(seq):
            return sum(
                (x["lid"] != y["lid"]) * 5.5 + (x["target"] != y["target"]) * 2 + 0.1
                for x, y in zip(seq, seq[1:], strict=False)
            )

        best = min(cost(seq) for seq in itertools.permutations(rows))
        observed = sum(b["setup_min"] for b in lots(result, 4)[1:])
        self.assertAlmostEqual(observed, best)

    def test_large_stage_preserves_baseline_or_improves(self):
        rows = [product(f"P{i}", 47 + i % 12, lid=("screw", "flip", "straw")[i % 3]) for i in range(16)]
        result = plan(rows)
        costs = result["comparison"]
        self.assertLessEqual(costs["optimized"]["setup_min"], costs["batched"]["setup_min"])
        self.assertEqual(len(lots(result, 4)), 12)
        self.assertEqual(len(lots(result, 4)[0]["ids"]), 2)
        self.assertEqual(result, plan(rows))

    def test_feedback_is_not_a_design_edit(self):
        rows = [product("A"), product("B", 64, alternatives=[62, 63, 63, 64])]
        saved = copy.deepcopy(rows)
        result = plan(rows)
        self.assertEqual(rows, saved)
        self.assertEqual(len(result["suggestions"]), 1)
        item = result["suggestions"][0]
        self.assertEqual(item["to_mm"], 63)
        self.assertTrue(item["requires_engineering_review"])
        self.assertFalse(item["applied"])
        self.assertEqual(len(lots(result, 3)), 2)
        after = plan([product("A"), product("B")])["comparison"]["optimized"]
        self.assertEqual(item["scenario"], after)
        self.assertEqual(
            item["net_saving_usd"],
            result["comparison"]["optimized"]["setup_cost_usd"] - after["setup_cost_usd"] - 10,
        )
        for settings in ({"per_unit_delta_usd": 1}, {"qualification_cost_usd": 100}):
            self.assertEqual(plan(rows, settings)["suggestions"], [])
        for key in ("target", "lid", "neck", "gasket", "body", "interface"):
            rows[1]["locked"] = [key]
            self.assertEqual(plan(rows)["suggestions"], [])
        rows[1].update(locked=[], alternatives=[])
        self.assertEqual(plan(rows)["suggestions"], [])

    def test_alternative_must_fit_template(self):
        rows = [product("A", 63), product("B", 55, diameter=66, alternatives=[63])]
        self.assertEqual(plan(rows, {"qualification_cost_usd": 0})["suggestions"], [])

    def test_validation(self):
        for rows in (
            [],
            [product("X"), product("X")],
            [product("P", neck=62.7)],
            [product("P", gasket=55)],
            [product("P", qty=0)],
            [product("P", qty=True)],
            [product("P", height=float("nan"))],
            [product("P", alternatives="63")],
            [product("P", locked="neck")],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                plan(rows)
        for settings in (
            {"hourly_rate_usd": -1},
            {"interface_min": float("inf")},
            {"styl_min": 5},
            {"tolerance_mm": -1},
        ):
            with self.assertRaises(ValueError):
                plan(bottles(), settings)

    def test_single_order_without_custom_work(self):
        result = plan([product("X")], {"hourly_rate_usd": 0})
        self.assertEqual([r["step"] for r in result["batches"]], [1, 2, 3, 4, 7])
        self.assertEqual(result["comparison"]["optimized"]["setup_cost_usd"], 0)
        self.assertEqual(result["batches"][0]["setup_min"], 0)
        self.assertEqual(result["comparison"]["optimized"]["setup_min"], 48)


if __name__ == "__main__":
    unittest.main()
