"""Geometry-only regression fixtures. No authoring keys or stored reference answers."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cadquery as cq

from manufacturing.step_geometry import analyze, flatten
from manufacturing.step_scan import scan


def ring(outer, bore, height):
    return cq.Workplane("XY").circle(outer).circle(bore).extrude(height).val()


def plate(side=1):
    # Two dissimilar blind pockets distinguish a reflected plate from a rotation.
    blank = cq.Workplane("XY").box(30, 20, 6)
    for x, y, radius in [(7, 2, 2), (-3, -5, 1)]:
        tool = cq.Workplane("XY").center(side * x, y).circle(radius).extrude(4)
        blank = blank.cut(tool)
    return blank.val()


class StepScanTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "reports"

    def step(self, filename, **items):
        assembly = cq.Assembly(name="sample")
        for name, shape in items.items():
            assembly.add(shape, name=name)
        path = self.folder / filename
        assembly.export(str(path), exportType="STEP")
        return path

    def test_read_only_scan_deduplicates_by_product_and_survives_reposing(self):
        piece = plate()
        posed = piece.rotate((0, 0, 0), (0, 0, 1), 37.4).translate((71, -89, 33))
        self.step("first.step", one=piece, two=piece.translate((0, 0, 18)))
        self.step("second.STP", different_name=posed)
        self.step("=1+2.step", one=ring(8, 5, 3))
        originals = {p: p.read_bytes() for p in self.folder.iterdir()}
        report = scan(self.folder, self.output)
        self.assertEqual(
            [report[k] for k in ("products", "solids", "shapes", "shared_shapes")],
            [3, 4, 2, 1],
        )
        self.assertEqual(report["mode"], "read_only")
        shapes = [row for row in report["families"] if row["level"] == "shape"]
        common = next(row for row in shapes if row["count"] == 3)
        self.assertEqual(common["ids"], ["first.step", "second.STP"])
        self.assertAlmostEqual(common["commonality"], 2 / 3)
        self.assertEqual(common["role"], "unknown")
        self.assertEqual(common["interchangeability"], "unverified")
        self.assertTrue(all(p.read_bytes() == content for p, content in originals.items()))
        library = json.loads((self.output / "step_library.json").read_text())
        self.assertEqual(library["families"], report["families"])
        self.assertEqual(len(library["components"]), 4)
        with (self.output / "step_components.csv").open(encoding="utf-8-sig") as src:
            self.assertIn("'=1+2.step", {row["file"] for row in csv.DictReader(src)})
        self.assertTrue((self.output / "step_families.csv").exists())
        with self.assertRaises(FileExistsError):
            scan(self.folder, self.output)

    def test_same_diameter_but_different_bore_or_height(self):
        files = [
            self.step(f"{i}.step", default=ring(23, bore, height))
            for i, (bore, height) in enumerate([(20, 5), (20, 5.05), (20.05, 5)])
        ]
        self.assertEqual(len({p["group"] for p in analyze(files)["components"]}), 3)

    def test_single_solid_without_assembly_tree(self):
        path = self.folder / "plain.step"
        cq.exporters.export(cq.Workplane("XY").box(20, 30, 40), str(path))
        [solid] = analyze([path])["components"]
        self.assertEqual(solid["role"], "unknown")
        self.assertAlmostEqual(solid["volume"], 24000)

    def test_mirror_image_does_not_match(self):
        files = [self.step("a.step", plate=plate()), self.step("b.step", plate=plate(-1))]
        report = analyze(files)
        self.assertEqual(report["stats"]["candidates"], 1)
        self.assertEqual(len({p["group"] for p in report["components"]}), 2)

    def test_multi_solid_leaf_keeps_placement_and_occurrence(self):
        washer = ring(10, 6, 2)
        pair = cq.Compound.makeCompound([washer, washer.translate((0, 0, 7))])
        sub = cq.Assembly(name="cartridge", loc=cq.Location((72, -19, 45)))
        sub.add(pair, name="stack")
        path = self.step("stack.step", cartridge=sub)
        entries = list(flatten(path))
        self.assertEqual({ref for ref, _ in entries}, {"stack", "stack#2"})
        for (_, solid), z in zip(
            sorted(entries, key=lambda item: item[1].Center().z), [46, 53], strict=True
        ):
            self.assertAlmostEqual(solid.Center().x, 72)
            self.assertAlmostEqual(solid.Center().y, -19)
            self.assertAlmostEqual(solid.Center().z, z)

    def test_function_uses_geometry_not_names(self):
        vessel = (
            cq.Workplane("XY")
            .circle(32)
            .extrude(160)
            .cut(cq.Workplane("XY", origin=(0, 0, 3)).circle(29).extrude(160))
        )
        path = self.step(
            "bottle.step",
            sleeve=ring(32, 29, 14).translate((0, 0, 160)),
            lid=ring(32, 29, 2).translate((0, 0, 174)),
            seal=cq.Workplane("XY", origin=(0, 0, 176)).circle(34).extrude(10),
            neck=ring(34, 32, 45).translate((0, 0, 31)),
            cap=vessel,
        )
        parts = analyze([path])["components"]
        self.assertEqual(
            {p["source_reference"]: p["role"] for p in parts},
            {
                "cap": "body",
                "lid": "gasket",
                "sleeve": "neck",
                "seal": "lid",
                "neck": "accessory",
            },
        )

    def test_invalid_input_creates_no_reports(self):
        with self.assertRaises(ValueError):
            scan(self.folder, self.output)
        path = self.folder / "bad.step"
        path.write_text("not a STEP file")
        with self.assertRaises(ValueError):
            scan(self.folder, self.output)
        path.write_text("ISO-10303-21; REFERENCE; END-ISO-10303-21;")
        with self.assertRaises(ValueError):
            scan(self.folder, self.output)
        (self.folder / "alias.step").symlink_to(path)
        with self.assertRaisesRegex(ValueError, "non-symlink"):
            scan(self.folder, self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
