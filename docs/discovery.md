# Find shared parts across existing CAD orders

Start with [100 synthetic water bottle designs](../examples/synthetic100). Each file represents one order for one bottle. The [fixture generator](../scripts/build_discovery_fixture.py) shuffles the filenames, solid order and placement. It runs separately from discovery. All designs come from the same generator, so this experiment cannot establish accuracy on independent customer designs.

## Inspect the files locally

From the repository root, run `./scripts/setup.sh` once. Then run the following command without an API key.

```bash
./agent run examples/synthetic100 --inspect-only --out runs/inspection
```

Look for `inspected` in `runs/inspection/status.json`. The supplied files yield **100 orders, 432 solid occurrences and 15 groups of structural observations**. Use a fresh output directory outside the CAD folder for each run, or omit `--out` for a timestamped directory.

* `evidence.json` links each part ID to its order, source digest, occurrence number, relative position and measurements.
* `observations.json` links structural patterns to part IDs. The program compares face types, relative proportions, circular edges and placement. Each group has an example and measurement ranges. Parts in one group will share a model decision, so review ambiguous groups.
* Geometry IDs track which STEP solids matched a representative after alignment and a solid intersection test. The algorithm allows translations and rotations about the vertical axis. Use upright assemblies with a common +Z direction. One fused solid remains one observation.

## Ask DeepSeek to infer functions

Live requests incur API charges. Configure `DEEPSEEK_API_KEY` in your shell before running. The default model is `deepseek-v4-pro`. The prompt asks for concise Chinese labels and recommendations. The local HTML report is also in Chinese.

```bash
./agent run examples/synthetic100 --out runs/discovery
.venv/bin/python scripts/check_discovery.py runs/discovery --source examples/synthetic100
```

DeepSeek names functional families using the observations. It can mark uncertain cases for review. The code checks that each observation appears exactly once, rejects unknown IDs and maps the decisions back to individual parts. DeepSeek then compares members across orders and proposes local checks, shared operations and a high-level sequence. The software checks references and computes counts. Directory mode has no fallback to the five-bottle rules.

Open `runs/discovery/report.html` and filter by order. Follow the part IDs through `bom.csv`, `batches.csv` and `reviews.json`. See `sequence.json` for suggested stages and `plan.json` for the full record. The checker verifies source digests, group membership, cross-order links and quantities. Engineering approval is a separate step.

## Read the recorded example

In the run shown in the film, DeepSeek found five functions. Bodies, necks, seals and lids appear in every order. Sleeves appear in 32 of 100 orders, giving the sleeve family 32% order coverage. Rerunning the model can change its labels and recommendations.

Two seals in orders 001 and 002 (`P3` and `P8`) matched the same flat profile. The seal in order 015 (`P65`) had the same outside diameter, bore and height, but a groove 0.5 mm deep. The program kept the 18 flat and seven grooved seals in separate geometry groups. A designer must check whether the groove was intentional before changing anything.

| Count | Meaning |
| --- | --- |
| 66 | Repeated geometry groups spanning 409 parts. The inferred function, geometry ID and supplied attributes agree within each group. |
| 2 | Additional process suggestions for cutting seals and sleeves. These reuse parts already counted. |
| 9 | Review items. The original CAD files remain unchanged. |
| 89 | Fabrication jobs in the film's separate simulation, assuming the 66 groups pass engineering review and the remaining 23 parts run individually. |

**The directory agent stops at recommendations.** The film adds hypothetical machine availability, setup and cycle times, full-batch transfer and assembly rules to illustrate a schedule. A real release requires verified material, interface, tolerance, tooling and capacity data.

To reproduce the two timelines without model credentials, run `python3.12 scripts/simulate_schedule.py --out runs/timelines`. The [simulation](../scripts/simulate_schedule.py) reads the [recorded part assignments](../demo-data/cad100/parts.csv) and writes `individual.csv` and `batched.csv`. It uses the recorded assignments even if you have run the live model again.

## Use your own designs

Keep one export per order. Discovery recursively reads 1–100 trusted `.step`, `.stp` or self-contained UTF-8 `.scad` files, sorted by relative path. Limits are 32 MiB per file, 256 MiB in total and 2,500 occurrences. OpenSCAD inspection reads reachable calls statically. It cannot verify solid geometry, loops or complex module boundaries. A multi-solid STEP export provides stronger evidence.

Optional `--facts facts.json` entries use the exact relative file path as a key. A quantity-only entry can be as simple as `{"order/item.step": {"qty": 3}}`. For part attributes, add the `sha256` from local inspection alongside `qty`, then add a `parts` object keyed by the one-based occurrence number as a string. Supported attributes are `material`, `interface`, `tolerance`, `approved_spec`, `customization` and `locked`. Use verified, concise strings for these fields.

**Review data before sending it.** Live requests include geometry summaries, warnings, selected factory facts and, for OpenSCAD, module names and symbolic expressions. Source files, relative paths and the `approved_spec` attribute stay local. Protect the output folder because it contains source identifiers and design data.
