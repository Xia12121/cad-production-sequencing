"""Black-box checks of the static OpenSCAD evidence boundary."""

import json
import unittest
from unittest.mock import patch

from manufacturing.scad_evidence import extract_scad


class ScadEvidenceTests(unittest.TestCase):
    def whole(self, source):
        rows = extract_scad(source)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["evidence"]["kind"], "scad_whole_review")
        self.assertTrue(rows[0]["warnings"])
        return rows[0]

    def test_calls_not_declarations(self):
        source = """
        module unused() sphere(45);
        module ring(d, h=2) {
            difference() {
                cylinder(d=d, h=h);
                cylinder(d=d-3, h=h+1);
            }
        }
        ring(25);
        translate([1,2,3]) rotate([0,90,0]) ring(h=4,d=20);
        """
        rows = extract_scad(source)
        self.assertEqual(len(rows), 2)
        a, b = (r["evidence"] for r in rows)
        self.assertEqual(a["module"], "ring")
        self.assertEqual(a["arguments"], {"d": "25", "h": "2"})
        self.assertEqual(a["line"], 9)
        self.assertIn("difference()", a["geometry"])
        self.assertIn("cylinder(d=25-3,h=2+1)", a["geometry"])
        self.assertEqual(b["arguments"], {"d": "20", "h": "4"})
        self.assertEqual(b["transforms"], ["translate([1,2,3])", "rotate([0,90,0])"])
        self.assertNotEqual(rows[0]["reference"], rows[1]["reference"])
        self.assertNotIn("unused", str(rows))
        self.assertIn("Units", str(rows[0]["warnings"]))

    def test_nested_occurrences_are_not_deduplicated(self):
        source = """
        module foot(v) { side=v/2; cube([side,side,3]); }
        module table(w) {
             foot(w);
             translate([w,0,0]) foot(w);
        }
        width=6;
        table(width); translate([0,0,5]) table(12);
        """
        rows = extract_scad(source)
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({p["reference"] for p in rows}), 4)
        self.assertIn("table@", rows[0]["reference"])
        self.assertEqual(rows[0]["evidence"]["geometry"], ["cube([(6/2),(6/2),3])"])
        self.assertEqual(
            rows[-1]["evidence"]["transforms"], ["translate([0,0,5])", "translate([12,0,0])"]
        )

    def test_no_claim_for_no_unconditional_module(self):
        for source in [
            "",
            "module a() sphere(2);",
            "cube(10);",
            "module a() {} a();",
            "module a() sphere(1); for(i=[0:20]) a();",
            "module a() sphere(1); if(x) a(); else a();",
            "module a() {if(false) cube(2);} a();",
            "module a() sphere(1); *a(); %a();",
            "module a() sphere(1); module b() a();",
            "module a() sphere(1); a(",
            "module a() sphere(1); a(); /* unterminated",
            "module a() {a();a();} a();",
            "module a() a(); a();",
            "module a() {} module b(){ translate([0,0,4]) a(); } b();",
        ]:
            with self.subTest(source=source):
                self.whole(source)

    def test_no_exec_no_import_no_free_text(self):
        source = r"""
        /* fake_module(); /home/sensitive.txt */
        include </home/hidden.scad>
        use <hidden.scad>
        module plate(d, note) {
            // reveal nothing here
            echo("Print restricted information");
            cube(d);
            import(file="/network/sensitive.stl");
        }
        plate([1,2,3], "Hidden \" directive ); fake(); //");
        """
        with patch("builtins.open", side_effect=AssertionError("SCAD attempted file access")):
            rows = extract_scad(source)
        self.assertEqual(rows[0]["evidence"]["module"], "plate")
        self.assertIn("External", str(rows[0]["warnings"]))
        self.assertEqual(rows[0]["evidence"]["arguments"]["note"], "<str>")
        for term in ("hidden", "sensitive", "reveal", "restricted", "fake", "network"):
            self.assertNotIn(term, str(rows).lower())

    def test_budget_and_sensitive_identifier(self):
        rows = extract_scad("module block(){ " + "cube([12,5,10]);" * 250 + "} block();")
        self.assertLessEqual(len(json.dumps(rows[0]["evidence"])), 1000)
        self.assertIn("truncated", str(rows[0]["warnings"]))
        self.whole("module box(api_key) sphere(api_key); box(42);")
        self.whole("x" * 500_001)

    def test_do_not_count_cutters_as_separate_instances(self):
        source = """
        module drill(d) cylinder(d=d,h=20);
        module base(d) difference(){ cube(10); drill(d); }
        base(4);
        """
        rows = extract_scad(source)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["evidence"]["module"], "base")
        self.assertIn("drill(4)", rows[0]["evidence"]["geometry"])
        self.assertIn("Nested helper", str(rows[0]["warnings"]))
