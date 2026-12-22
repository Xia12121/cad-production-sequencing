# Agent-Based Production Planning for Customized CAD Assemblies

A language model can generate a different product for every customer. A small manufacturer still has to make all those products on the same machines. When a change of tooling takes longer than machining a part, processing each design in isolation can consume much of the available capacity.

**Which operations can several orders share while preserving each customer's design?** We study this question with 100 existing water bottle assemblies, one per order. The agent identifies recurring component functions and proposes shared work. The software verifies which solids actually match. A scheduling simulation then measures how these decisions affect the time needed to complete all 100 orders.

https://github.com/user-attachments/assets/7821eab7-aab7-4469-9aff-8c669c77d083

*3 min 14 s · English narration and captions.* If playback starts muted, select the speaker icon to hear the narration.

[Download video](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/media/100-bottles-en.mp4) · [Subtitles](media/100-bottles-en.srt) · [Run the demo](#run-the-demo)

## How the method works

### 1. Infer component families from the assemblies

The input is a set of completed CAD assemblies. The [inspection code](manufacturing/step_geometry.py) extracts the solids in each STEP file and retains the order ID of every part. It records surface types, proportions, circular edges and position within the assembly. Parts with similar observations share a structural description.

The agent infers a function from each description. A thin ring between a cap and a neck suggests a seal. A ring around the lower body suggests a sleeve. The agent can assign several different profiles to the same function or flag an uncertain assignment for review. It receives no fixed catalog of component families or nominal sizes.

We measure **family commonality** as the fraction of distinct orders containing at least one member of the family. In the [recorded analysis](demo-data/cad100/parts.csv), 432 solids yielded 15 structural patterns and five inferred families. Every order contained a body, neck, seal and lid. The sleeve family covered 32% of orders.

### 2. Determine which parts can share a batch

Commonality measures how often a function recurs. To manufacture parts together, the shop also needs evidence that their shapes and process requirements agree.

The geometry check screens candidates by height, volume, surface area and principal moments. It aligns surviving candidates by translation and rotation about the vertical axis, then computes the volume of their intersection. A match requires the combined volume outside the intersection, divided by the larger solid's volume, to be at most $10^{-6}$. This threshold controls numerical error in the CAD comparison. Manufacturing tolerances require a separate engineering check.

This distinction matters for seals. Two profiles share a 48 mm outer diameter, a 44 mm bore and a 2 mm thickness. A groove only 0.5 mm deep changes the volume enough to separate them at the screening stage. The agent flags this pair for review against the mating surface. An engineer decides whether to retain the groove or revise the seal locally. The recorded run produced nine review items and left the CAD files unchanged.

The [batching code](manufacturing/discovery_plan.py) groups parts across orders when their **inferred function, verified geometry and supplied specifications** agree. Before release, an engineer must verify the material, tolerances, interfaces and tooling. The simulation assumes approval of 66 groups covering 409 parts. The remaining 23 parts run individually, giving **89 fabrication jobs**. Two additional suggestions for shared processes cover parts already assigned to jobs, so they add no jobs to the simulation.

### 3. Schedule fabrication and assembly

The agent recommends shared operations and their sequence. A separate [scheduler](scripts/simulate_schedule.py) computes start and finish times under explicit [shop assumptions](docs/scheduling-100.md).

- **Fabrication.** Five stations work in parallel, one per family. Each station processes one job at a time, in ascending order of the lowest order ID in each job. A setup is required for the first job and whenever geometry changes. Job duration equals setup time plus quantity times unit processing time.
- **Order release.** A batch releases all of its parts together. Each part retains its order ID. An order becomes ready at the latest finish time among its required parts.
- **Customization and assembly.** Engraving is deferred until the full set of parts is ready. Orders enter engraving by readiness time, with ties broken by order ID. Engraving and assembly each start when both the order and the station are available.

## Results for 100 synthetic orders

Both simulations start at 08:00 with identical machines, quantities and processing times.

| Policy | Fabrication jobs | Machine setups | All orders complete | Elapsed time |
| --- | ---: | ---: | ---: | ---: |
| [One by one](demo-data/cad100/individual.csv) | 432 | 402 | 17:43 | 9 h 43 min |
| [Batch parts](demo-data/cad100/batched.csv) | 89 | 89 | 13:47 | 5 h 47 min |

The body station finishes last in both schedules. It spends 200 minutes making the same 100 bodies. Batching reduces its setup count from 95 to 36. At four minutes per setup, **59 fewer setups save 236 minutes**. Other stations operate in parallel, so adding up their savings would overstate the effect on total production time.

The [100 STEP files](examples/synthetic100) come from one generator. The result illustrates how repeated geometry affects a simulated shop. Estimating savings for a real factory requires independent designs, verified specifications and measured machine times.

## Run the demo

**[Download the offline demo (.zip)](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/100-bottles-demo.zip)**

Unzip the archive and open `index.html` in a desktop browser. The page includes the recorded component assignments and recalculates the schedule locally. It requires no installation, account or API key.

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

Use a full checkout for the commands below. The offline ZIP contains only the interactive page. The schedule replay requires Git and Python 3.9 or later.

```bash
git clone https://github.com/Xia12121/cad-production-sequencing.git
cd cad-production-sequencing
python3 scripts/simulate_schedule.py --out runs/cad100
```

Open `runs/cad100/individual.csv` and `runs/cad100/batched.csv`. Each row describes one machine task. The `orders` and `parts` columns preserve the mapping back to the original assemblies. To verify both schedules, run `python3 -m unittest tests.test_schedule_100 -v`.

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

Open `runs/discovery/report.html` to review the proposed families, batches and sequence. A new analysis produces recommendations for your designs. Both schedule replays use the recorded 100-order dataset.
