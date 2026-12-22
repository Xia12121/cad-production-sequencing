# Agent-Based Production Planning for Customized CAD Assemblies

A language model can generate a different product for every customer. A small manufacturer still has to make all those products on the same machines. When a change of tooling takes longer than machining a part, processing each design in isolation can consume much of the available capacity.

**When can a local CAD repair turn a one-off part into a batch member?** The agent identifies functional families across 100 synthetic bottle assemblies. A local CAD tool uses matching designs and a mating neck to correct eight deliberately undersized shoulders. Regrouping the verified solids eliminates eight body setups and brings the simulated finish forward by **32 minutes** under the same batching policy.

[![Linhan Xia, advised by Prof. Yifu Li. Open the 100-bottle film.](media/bottles-cover.jpg)](media/100-bottles-en.mp4?raw=true)

**[Watch the film](media/100-bottles-en.mp4?raw=true)** · 4 min 10 s · English narration and captions · [Subtitles](media/100-bottles-en.srt) · [Run the demo](#run-the-demo) · [中文说明](docs/guide.zh-CN.md)

Jump to **01:29** for the shoulder test, **01:57** for STEP verification and regrouping, or **03:49** for the effect of repair alone.

## How the method works

### 1. Infer component families from the assemblies

The input is a set of completed CAD assemblies. The [inspection code](manufacturing/step_geometry.py) extracts the solids in each STEP file and retains the order ID of every part. It records surface types, proportions, circular edges and position within the assembly. Parts with similar observations share a structural description.

The agent infers a function from each description. A thin ring between a cap and a neck suggests a seal. A ring around the lower body suggests a sleeve. The agent can assign several different profiles to the same function or flag an uncertain assignment for review. It receives no fixed catalog of component families or nominal sizes.

We measure **family commonality** as the fraction of distinct orders containing at least one member of the family. In the [recorded analysis](demo-data/cad100/parts.csv), 432 solids yielded 15 structural patterns and five inferred families. Every order contained a body, neck, seal and lid. The sleeve family covered 32% of orders.

### 2. Distinguish a design choice from a fit error

Commonality measures how often a function recurs. To manufacture parts together, the shop also needs evidence that their shapes and process requirements agree.

The geometry check screens candidates by height, volume, surface area and principal moments. It aligns surviving candidates by translation and rotation about the vertical axis, then computes the volume of their intersection. A match requires the combined volume outside the intersection, divided by the larger solid's volume, to be at most $10^{-6}$. This threshold controls numerical error in the CAD comparison. Manufacturing tolerances require a separate engineering check.

This distinction matters for seals. Two profiles share a 48 mm outer diameter, a 44 mm bore and a 2 mm thickness. A groove only 0.5 mm deep changes the volume enough to separate them at the screening stage. The inspection flags this pair for review against the mating surface. The groove may serve a purpose, so the experiment preserves it. The original nine review items remain separate from the eight controlled deviations below.

### 3. Refine one component and verify the exported assembly

We introduce a 0.8 mm diameter shortfall into [copies of eight assemblies](examples/refinement100/before/), one per body platform. The other 92 assemblies stay as supplied. The [test specification](examples/refinement100/spec.json) requires the shoulder diameter to match its own neck within ±0.10 mm and the radial contact width to reach at least 1.90 mm. These are assumptions for this synthetic study.

For **order 026**, [body P108 before repair](examples/refinement100/before/O026.step) measures 47.2 mm across the joint. Its mating neck and four conforming bodies in orders 001, 038, 042 and 098 agree on 48.0 mm. The [repair routine](manufacturing/refinement.py) changes only the outer radius at the top of the shoulder. The contact width grows from 1.6 to 2.0 mm while the bore stays at 44 mm.

![Order 026 before and after refinement. The shoulder diameter changes from 47.2 to 48.0 mm.](docs/shoulder-refinement.jpg)

The program reopens the [revised STEP assembly](demo-data/refinement100/cad/after/O026.step), verifies the section and checks the other solids at their original positions. It repeats solid matching over all 432 parts, withholding the eight bodies’ original shape and batch labels. P108 moves from an individual job into B002, which grows from four bodies to five. See [all eight measurements and references](demo-data/refinement100/cad/report.json).

The [batching code](manufacturing/discovery_plan.py) groups parts across orders when their **inferred function, verified geometry and supplied specifications** agree. Before release, an engineer must verify the material, tolerances, interfaces and tooling. The simulation assumes approval of 66 groups covering 409 parts. The remaining 23 parts run individually, giving **89 fabrication jobs**. Two additional suggestions for shared processes cover parts already assigned to jobs, so they add no jobs to the simulation.

### 4. Schedule fabrication and assembly

The agent recommends shared operations and their sequence. A separate [scheduler](scripts/simulate_schedule.py) computes start and finish times under explicit [shop assumptions](docs/scheduling-100.md).

- **Fabrication.** Five stations work in parallel, one per family. Each station processes one job at a time, in ascending order of the lowest order ID in each job. A setup is required for the first job and whenever geometry changes. Job duration equals setup time plus quantity times unit processing time.
- **Order release.** A batch releases all of its parts together. Each part retains its order ID. An order becomes ready at the latest finish time among its required parts.
- **Customization and assembly.** Engraving is deferred until the full set of parts is ready. Orders enter engraving by readiness time, with ties broken by order ID. Engraving and assembly each start when both the order and the station are available.

## Results for 100 synthetic orders

All four simulations start at 08:00 with identical quantities, machines and processing times. The before rows model what the queues would look like with out-of-spec bodies. They are hypothetical and cannot authorize production.

| CAD state | Dispatch | Fabrication jobs | Body setups | All setups | Last order |
| --- | --- | ---: | ---: | ---: | ---: |
| Before repair | [One by one](demo-data/refinement100/before/individual.csv) | 432 | 97 | 404 | 17:51 |
| Refined | [One by one](demo-data/refinement100/after/individual.csv) | 432 | 95 | 402 | 17:43 |
| Before repair | [Batch parts](demo-data/refinement100/before/batched.csv) | 97 | 44 | 97 | 14:19 |
| Refined | [Batch parts](demo-data/refinement100/after/batched.csv) | 89 | 36 | 89 | 13:47 |

**Effect of refinement at fixed batching.** The body station spends 200 minutes processing 100 bodies in either case. Eight fewer setups at four minutes each reduce setup time from 176 to 144 minutes. Order 026 finishes at 10:23 instead of 11:39. Since parts leave each batch together, some orders wait longer. Across [all 100 orders](demo-data/refinement100/orders.csv), 59 finish earlier, 11 are unchanged and 30 finish later.

**Effect of batching at fixed geometry.** On the refined assemblies, switching from individual dispatch to batches saves 236 minutes (17:43 to 13:47). This comparison has a different baseline. The repairs restore the original 100-design batch assignments, so the refined finish matches the original clean reference run.

![Before and after body schedules under a fixed dispatch policy](docs/refined-schedule.jpg)

The [100 STEP files](examples/synthetic100) come from one generator. The result illustrates how repeated geometry affects a simulated shop. Estimating savings for a real factory requires independent designs, verified specifications and measured machine times.

## Run the demo

**[Download the offline demo (.zip)](100-bottles-demo.zip?raw=true)**

Unzip the archive and open `index.html` in a desktop browser. The page includes the recorded component assignments and recalculates the schedule locally. It requires no installation, account or API key.

### Compare a repaired body and its schedule

1. Open **CAD refinement → Inspect changes**. Choose **Order 026** to inspect the shoulder sections, reference body, batch size and completion times. Select another affected order to compare its results.
2. Keep **Batch parts** selected and switch between **Before** and **Refined**. The model, bill of materials, timeline and CSV export follow the selected geometry. Changing machine times recalculates both schedules.
3. In a full checkout, **Watch film** loads the video from the adjacent `media` directory. The lightweight ZIP includes only the interactive page.

### Inspect a batch and follow an order

1. Select **How it works → Compare two seals**. The flat seal `P3` belongs to batch `B003` with 18 pieces. The cross sections show why the grooved seal needs a different batch.
2. Select **Inspect P65**. The model switches to Order 015. In **Order breakdown**, the **Seal** row shows seven pieces in `B042`. Choose **Why this batch?** to see the orders that share it.
3. Close the comparison and choose **Order 003** above the model. Select **Sleeve** to highlight its fabrication job, then **Trace Order 003** below the timeline.
4. Move the slider from **08:33:30** to **08:34**. The status changes from **4/5 parts ready** to **Engraving** as the body arrives. At **08:35** it reads **Assembling**, then **Complete** at **08:37**.

### Test the effect of setup time

1. Under **Production strategy**, select **Reset**. Switch between **One by one** and **Batch parts**. Read **All orders complete** and **Setups** and compare them with the table above.
2. Open **Machine times**. Change only **Setup time multiplier** to **0.5×**, then select **Apply & recalculate**. The comparison should show **14:33** for individual production and **12:35** for batching.
3. The difference falls from 236 to **118 minutes**. The same 59 body setups are avoided, each now worth two minutes. Select **Reset** to restore the original times.
4. Select **One by one** and choose **Export CSV**. Repeat with **Batch parts**. Filter `station` to `Body` and sum `setup_min`. At the default settings the totals are **380 minutes** individually and **144 minutes** in batches.

## Reproduce the schedules in Python

From the repository root, replay the checked-in part assignments with Python 3.9 or later. This needs only the standard library.

```bash
python3 scripts/compare_refinement.py --out runs/comparison
python3 -m unittest tests.test_compare_refinement tests.test_schedule_100 -v
```

The output includes four schedule CSVs, [summary metrics](demo-data/refinement100/comparison.json) and a per-order comparison. Each fabrication row preserves the part IDs and order IDs in the same sequence.

### Rebuild from STEP

For the complete experiment, set up the pinned CAD environment and choose a fresh output directory. The command reuses recorded family assignments, measures the 100 assemblies, repairs the affected bodies, verifies both grouping passes, runs all four simulations and builds a new interactive page. It runs locally without an API key.

```bash
./scripts/setup.sh
./agent refine100 --out runs/refined
.venv/bin/python -m unittest tests.test_refinement_cad -v
```

Open `runs/refined/index.html` and inspect `runs/refined/cad/report.json`. Add `--regenerate` with a new output path to recreate the test deviations from the clean designs. The [method and limits](docs/scheduling-100.md) explain how the controlled test differs from discovery on new designs.

## Analyze your own CAD assemblies

Use Bash with uv or Python 3.12 and venv support. Place one upright, multi-solid STEP file per order in `my-cad/`. From the repository root, run the following commands for a local inspection.

```bash
./scripts/setup.sh
./agent run my-cad --inspect-only --out runs/inspection
```

Check `runs/inspection/evidence.json` for part measurements and `observations.json` for structural patterns. For a live agent run, first review the [data sent to the model](docs/discovery.md#use-your-own-designs) and [configure API access](docs/discovery.md#3-run-the-agent). Live analysis incurs API charges.

```bash
./agent run my-cad --out runs/discovery
```

Open `runs/discovery/report.html` to review the proposed families, batches and sequence. A new analysis produces recommendations for your designs. Automatic editing is scoped to the synthetic body template in `refine100`. The general directory workflow keeps customer models read-only.
