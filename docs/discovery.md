# Find shared parts across existing CAD orders

Start with [100 synthetic water bottle designs](../examples/synthetic100). Each file represents one order for one bottle. The [fixture generator](../scripts/build_discovery_fixture.py) shuffles the filenames, solid order and placement. It runs separately from discovery. All designs come from the same generator, so this experiment cannot establish accuracy on independent customer designs.

To reproduce the recorded schedules without a live analysis, clone the repository and [go to Step 5](#5-reproduce-the-schedules). That comparison needs only Python 3.9 or later.

## 1. Set up the project

Use Git and a Bash terminal. Clone the project and enter the directory that contains the `agent` launcher.

```bash
git clone https://github.com/Xia12121/cad-production-sequencing.git
cd cad-production-sequencing
```

For CAD inspection, install uv or Python 3.12 with venv support. Run this command once to create the project environment and install the pinned dependencies.

```bash
./scripts/setup.sh
```

## 2. Inspect the CAD files

Start with the sample directory. For your own designs, substitute the folder containing your [CAD exports](#use-your-own-designs). This command runs locally and requires no API key.

```bash
./agent run examples/synthetic100 --inspect-only --out runs/inspection
```

Look for `inspected` in `runs/inspection/status.json`. The supplied files yield **100 orders, 432 solid occurrences and 15 groups of structural observations**. Use a fresh output directory outside the CAD folder for each run, or omit `--out` for a timestamped directory.

* `evidence.json` links each part ID to its order, source digest, occurrence number, relative position and measurements.
* `observations.json` links structural patterns to part IDs. The program compares face types, relative proportions, circular edges and placement. Each group has an example and measurement ranges. Parts in one group will share a model decision, so review ambiguous groups.
* Geometry IDs track which STEP solids matched a representative after alignment and a solid intersection test. The algorithm allows translations and rotations about the vertical axis. Use upright assemblies with a common +Z direction. One fused solid remains one observation.

## 3. Run the agent

Review [what leaves your machine](#use-your-own-designs) before running live analysis. If you have verified specifications, append `--facts facts.json` to the inspection and analysis commands.

Live requests incur API charges. Configure `DEEPSEEK_API_KEY` in your shell before running. The agent writes its labels, recommendations and HTML report in Chinese. The second command checks the saved results locally.

```bash
./agent run examples/synthetic100 --out runs/discovery
.venv/bin/python scripts/check_discovery.py runs/discovery --source examples/synthetic100
```

The agent infers functional families from the observations. It can mark uncertain cases for review. The code checks that each observation appears exactly once, rejects unknown IDs and maps the decisions back to individual parts. The agent then compares members across orders and proposes local checks, shared operations and a high-level sequence. The software checks references and computes counts. Directory mode has no fallback to the five-bottle rules.

## 4. Review the recommendations

Open `runs/discovery/report.html` and filter by order. Follow the part IDs through `bom.csv`, `batches.csv` and `reviews.json`. See `sequence.json` for suggested stages and `plan.json` for the full record. The checker verifies source digests, group membership, cross-order links and quantities. Engineering approval is a separate step.

In the recorded analysis, part `P3` belongs to both `B003` and `B067`. Filter `batches.csv` by the `kind` column. The `geometry` proposal B003 groups 18 matching seals. The `process` proposal B067 suggests checking whether 100 seals can share a cutting operation. Adding the two quantities would double count those 18 seals.

### Interpreting the recorded analysis

In the recorded run, the agent identified five functions. Bodies, necks, seals and lids appear in every order. Sleeves appear in 32 of 100 orders, giving the sleeve family 32% order coverage. Rerunning the agent can change its labels and recommendations.

Two seals in orders 001 and 002 (`P3` and `P8`) matched the same flat profile. The seal in order 015 (`P65`) had the same outside diameter, bore and height, but a groove 0.5 mm deep. The program kept the 18 flat and seven grooved seals in separate geometry groups. A designer must check whether the groove was intentional before changing anything.

| Count | Meaning |
| --- | --- |
| 66 | Repeated geometry groups spanning 409 parts. The inferred function, geometry ID and supplied attributes agree within each group. |
| 2 | Additional process suggestions for cutting seals and sleeves. These reuse parts already counted. |
| 9 | Review items. The original CAD files remain unchanged. |
| 89 | Fabrication jobs in the scheduling simulation, assuming the 66 groups pass engineering review and the remaining 23 parts run individually. |

**The directory agent stops at recommendations.** The scheduler uses hypothetical machine availability, setup and cycle times, full-batch transfer and assembly rules to illustrate a schedule. A real release requires verified material, interface, tolerance, tooling and capacity data.

### Run the controlled repair experiment

The 100-order [body refinement experiment](scheduling-100.md#effect-of-local-refinement) uses the recorded family assignments and eight test assemblies with undersized shoulder rims. Run `./agent refine100 --out runs/refined` after setup. It measures, rebuilds and rechecks the edited bodies and recomputes the four schedules offline. The original STEP files and the nine discovery review items remain untouched.

## 5. Reproduce the schedules

Run the [simulation](../scripts/simulate_schedule.py) from the repository root. It reads the [recorded part assignments](../demo-data/cad100/parts.csv) independently of any live run. A new CAD analysis produces an advisory report and does not change the replay input.

```bash
python3 scripts/simulate_schedule.py --out runs/cad100
```

In `runs/cad100`, open `individual.csv` and `batched.csv`. Filter `station` to `Body` and sum `setup_min`. Then select `Assembly and inspection` and find the latest `finish` in each file.

| Check | individual.csv | batched.csv |
| --- | ---: | ---: |
| Body setup time | 380 min | 144 min |
| Last body complete | 17:40 | 13:44 |
| Last assembly complete | 17:43 | 13:47 |

The [shop assumptions and scheduling rules](scheduling-100.md) explain how the two queues differ.

## Use your own designs

Keep one export per order. Discovery recursively reads 1–100 trusted `.step`, `.stp` or self-contained UTF-8 `.scad` files, sorted by relative path. Limits are 32 MiB per file, 256 MiB in total and 2,500 occurrences. OpenSCAD inspection reads reachable calls statically. It cannot verify solid geometry, loops or complex module boundaries. A multi-solid STEP export provides stronger evidence.

Optional `--facts facts.json` entries use the exact relative file path as a key. A quantity-only entry can be as simple as `{"order/item.step": {"qty": 3}}`. For part attributes, add the `sha256` from local inspection alongside `qty`, then add a `parts` object keyed by the one-based occurrence number as a string. Supported attributes are `material`, `interface`, `tolerance`, `approved_spec`, `customization` and `locked`. Use verified, concise strings for these fields.

**Review data before sending it.** Live requests include geometry summaries, warnings, selected factory facts and, for OpenSCAD, module names and symbolic expressions. Source files, relative paths and the `approved_spec` attribute stay local. Protect the output folder because it contains source identifiers and design data.
