"""Re-evaluate archived CAD or regenerate the controlled shoulder deviations, offline."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from manufacturing.refinement import Assembly, mm, references, regroup, require  # noqa: E402

FIXTURE = ROOT / "examples/refinement100"
ORIGINAL = ROOT / "examples/synthetic100"
PARTS = ROOT / "demo-data/cad100/parts.csv"


def generate(config, files, by_order, folder):
    """Create the experimental inputs. No injected offsets go to the repair routine."""
    folder.mkdir()
    for order in config["orders"]:
        original = Assembly.read(files[order], by_order[order])
        od = mm(original.od + config["joint_od_offset_mm"])
        path = folder / f"{order}.step"
        original.write_variant(path, od)
        original.verify(Assembly.read(path, by_order[order]), od)


def refine(before, by_order, policy, folder):
    folder.mkdir()
    after = before.copy()
    changes = []
    for order, a in before.items():
        peers = references(a, before.values(), policy)
        if not peers:
            continue
        ref = peers[0]
        path = folder / f"{order}.step"
        a.write_variant(path, ref.od)
        b = Assembly.read(path, by_order[order])
        a.verify(b, ref.od)
        require(b.conforms(policy), f"{order}: failed joint verification")
        after[order] = b
        changes.append(
            dict(
                order=order,
                part=a.part,
                field="body_joint_od",
                before_mm=a.od,
                after_mm=b.od,
                target_mm=a.neck_od,
                tolerance_mm=policy["tolerance_mm"],
                before_land_mm=a.land,
                after_land_mm=b.land,
                reference_order=ref.order,
                reference_part=ref.part,
                peers=[p.part for p in peers],
                before_profile=a.profile,
                after_profile=b.profile,
                unchanged_parts=[pid for pid in a.pieces if pid != a.part],
            )
        )
    return after, changes


def evaluate(out, regenerate=False):
    spec = json.loads((FIXTURE / "spec.json").read_text())
    with PARTS.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by_order = defaultdict(list)
    for row in rows:
        by_order[row["order"]].append(row)
    files = dict(zip(sorted(by_order), sorted(ORIGINAL.glob("*.step")), strict=True))
    require(len(files) == 100 and len({r["part"] for r in rows}) == len(rows) == 432, "Dataset changed")
    source = FIXTURE / "before"
    if regenerate:
        source = out / "before"
        generate(spec["generator"], files, by_order, source)
    overlays = {p.stem: p for p in source.glob("*.step")}
    require(set(overlays) == set(spec["generator"]["orders"]), "Incomplete set of experimental inputs")
    require(overlays.keys() <= files.keys(), "Experimental input does not correspond to an order")
    files.update(overlays)
    before = {o: Assembly.read(path, by_order[o]) for o, path in files.items()}
    held_out = {before[o].part for o in overlays}
    initial, stats_before = regroup(rows, before, held_out)
    after, changes = refine(before, by_order, spec["policy"], out / "after")
    revised, stats_after = regroup(rows, after, held_out)
    ids = {row["part"]: row for row in revised}
    for change in changes:
        target = ids[change["part"]]
        batch = target["batch"]
        require(
            batch and all(ids[p]["batch"] == batch for p in change["peers"]),
            f"{target['order']}: revised solid does not match all references",
        )
        change.update(batch=batch, verified=True)
    for name, records in [("before", initial), ("after", revised)]:
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    report = dict(
        scope=spec["scope"],
        policy=spec["policy"],
        orders=len(files),
        parts=len(rows),
        geometry_checks=dict(before=stats_before, after=stats_after),
        changes=changes,
        production_release=False,
    )
    (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


def run(out, regenerate=False):
    """Publish outputs only if every proposed correction and both geometry passes succeed."""
    if out.exists():
        raise FileExistsError("Choose a new output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp) / "verified"
        work.mkdir()
        report = evaluate(work, regenerate)
        work.rename(out)
    return report


def experiment(out, regenerate=False):
    """Run both scheduling policies on measured CAD and package an offline report."""
    from scripts.build_lab import build_html
    from scripts.compare_refinement import compare

    if out.exists():
        raise FileExistsError("Choose a new output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        result = Path(tmp) / "experiment"
        cad = result / "cad"
        cad.mkdir(parents=True)
        evaluate(cad, regenerate)
        summary = compare(cad, result)
        (result / "index.html").write_text(build_html(cad), encoding="utf-8")
        # The movie documents the reference run. Keep the offline player functional.
        media = ROOT / "media"
        if (media / "100-bottles-en.mp4").is_file():
            (result / "media").mkdir()
            for name in ("100-bottles-en.mp4", "100-bottles-en.srt", "bottles-cover.jpg"):
                if (media / name).is_file():
                    copy2(media / name, result / "media" / name)
        result.rename(out)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/refinement100"))
    parser.add_argument("--regenerate", action="store_true", help="Rebuild the deviating inputs first")
    args = parser.parse_args()
    result = run(args.out, args.regenerate)
    for c in result["changes"]:
        print(
            f"{c['order']} {c['part']}: {c['before_mm']} -> {c['after_mm']} mm, "
            f"reference {c['reference_part']}, verified in {c['batch']}"
        )
    print(f"Read {result['parts']} solids. {len(result['changes'])} revisions. See {args.out}.")
