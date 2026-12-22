import tempfile
import unittest
from html import escape
from pathlib import Path

from manufacturing.discovery_report import export_report


def sample():
    return dict(model="DeepSeek", orders=[], parts=[], families=[], reviews=[], batches=[], sequence=[])


class ReportTests(unittest.TestCase):
    def render(self, result):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "results"
            self.assertIsNone(export_report(out, result))
            self.assertEqual([p.name for p in out.iterdir()], ["report.html"])
            return (out / "report.html").read_text(encoding="utf-8")

    def test_empty(self):
        page = self.render(sample())
        self.assertIn("暂无阶段建议", page)
        self.assertIn("当前范围内没有记录", page)
        self.assertIn("不可直接下发生产", page)

    def test_filter_keeps_peers_and_separates_candidates(self):
        run = sample()
        for i in range(100):
            oid = f"单-{i}"
            run["orders"].append(dict(id=oid, source="输入", qty=2))
            run["parts"].append(
                dict(
                    id=f"P{i}",
                    order=oid,
                    reference="底座",
                    shape=None,
                    evidence={},
                    warnings=["图纸待补"],
                    family="底座族",
                )
            )
        run["families"] = [
            dict(
                name="底座族",
                basis="同类特征",
                parts=[f"P{i}" for i in range(100)],
                order_count=100,
                quantity=200,
            )
        ]
        run["reviews"] = [dict(part="P1", peer="P99", reason="公差不同", action="复查")]
        for kind in ("stock", "geometry", "process", "approved_spec"):
            run["batches"].append(
                dict(
                    id=kind,
                    label=kind,
                    kind=kind,
                    parts=["P1", "P99"],
                    orders=["单-1", "单-99"],
                    quantity=4,
                    reason="依据",
                )
            )
        run["sequence"] = [dict(stage="复核图纸", detail="确认技术要求")]
        page = self.render(run)
        self.assertEqual(page.count("<option "), 101)
        self.assertEqual(page.count('data-orders="1 99"'), 5)
        self.assertIn('data-order="99"', page)
        self.assertIn("100 单 · 100 件号", page)
        self.assertIn("<strong>3</strong>候选批次", page)
        self.assertIn("<strong>1</strong>跨单零件族", page)
        for text in (
            "图纸待补",
            "缺少几何信息",
            "公差不同",
            "复核图纸",
            "同类特征",
            "毛坯候选",
            "几何共用候选",
            "共工序候选",
            "工厂已认可规格",
        ):
            self.assertIn(text, page)
        self.assertLess(page.index("已认可规格的合批"), page.index("工厂已认可规格"))

    def test_all_data_treated_as_text(self):
        danger = """</script><img src=x onerror="alert('!')">&"""
        run = sample()
        run["model"] = danger
        run["orders"] = [dict(id=danger, source=danger, qty=1)]
        run["parts"] = [
            dict(
                id=danger,
                order=danger,
                reference=danger,
                shape=danger,
                evidence={danger: danger},
                warnings=[danger],
                family=danger,
            )
        ]
        run["reviews"] = [dict(part=danger, peer=None, reason=danger, action=danger)]
        run["sequence"] = [dict(stage=danger, detail=danger)]
        page = self.render(run)
        self.assertIn(escape(danger), page)
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("</script>"), 1)
        self.assertNotIn("innerHTML", page)
        self.assertNotIn(danger, page)
        self.assertIn("default-src 'none'", page)
