# How 100 bottle designs reach the assembly bench

At 08:00, all 100 orders are ready to start. Each customer wants one bottle. Two decisions affect the finish time. We first hold batching fixed and change the CAD. We then keep the refined CAD fixed and change the dispatch policy.

## Effect of local refinement

The original 100 assemblies have no confirmed shoulder defects. To test the repair step, the [example generator](../scripts/refine_100.py) shrinks the shoulder’s outer diameter by 0.8 mm on eight copies while retaining their necks, bores and order identities. The controlled input consists of these [eight STEP files](../examples/refinement100/before/) and 92 unmodified originals. It models a possible generation error. No production release is implied.

| Batched geometry | Body setups | Body setup time | Processing | First bottle | Last bottle |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Uncorrected, hypothetical](../demo-data/refinement100/before/batched.csv) | 44 | 176 min | 200 min | 08:15 | 14:19 |
| [Refined](../demo-data/refinement100/after/batched.csv) | 36 | 144 min | 200 min | 08:17 | 13:47 |

The [local CAD procedure](../manufacturing/refinement.py) uses recorded functional assignments for the 432 solids. It measures circular edges and compares the body shoulder to the neck on the same order. In this example the diameters must agree within 0.10 mm and the annular contact width must reach 1.90 mm. For the undersized and flush joints here, radial contact width equals half the difference between the shoulder and bore diameters.

The only editable coordinate is the outer radius of the shoulder at the joint. All other body profile coordinates must match those of the reference platform. At least two other orders must already meet the fit requirements. Every eligible reference must agree on the diameter measured on the mating neck. The eight actual groups each supply four references. A lock, missing permission, inadequate evidence, incompatible bore or failed check stops the run before it publishes results. A repair cannot provide evidence for another repair.

For order 026 the shoulder measures 47.2 mm across and the neck measures 48.0 mm. The measured 44 mm bore leaves 1.6 mm of contact width. Increasing the shoulder radius by 0.4 mm restores a 2.0 mm contact width. The tool revolves the revised section, retains the other solids, exports STEP and reopens it. It verifies the reloaded profile, intersects non-target solids in assembly coordinates and checks geometry groups across all 432 parts before and after the edit. Unchanged parts supply the group identifiers. The eight edited bodies’ original labels are withheld during grouping.

Body P108 joins B002, moving its simulated release from 11:32 to 08:14. The lid arrives at 10:16, so order 026 finishes at 10:23 instead of 11:39. Order 001 waits two additional minutes for the larger batch. Across [all orders](../demo-data/refinement100/orders.csv), 59 finish earlier, 11 at the same time and 30 later. The final finish improves by 32 minutes. The model excludes engineering time and the cost of checking the design.

## Effect of batching after refinement

With geometry held at its verified state, batching finishes the last bottle **3 hours 56 minutes earlier**. The same comparison on the uncorrected parts gives 17:51 versus 14:19. The effect of a repair depends on the dispatch policy.

| Dispatch policy | Fabrication tasks | Machine setups | First bottle | Last bottle | Elapsed time |
| --- | ---: | ---: | ---: | ---: | ---: |
| [One part at a time](../demo-data/cad100/individual.csv) | 432 | 402 | 08:09 | 17:43 | 9 h 43 min |
| [Group compatible parts](../demo-data/cad100/batched.csv) | 89 | 89 | 08:17 | 13:47 | 5 h 47 min |

## What the CAD analysis found

In a recorded run on 100 synthetic STEP assemblies, the agent identified five component families from 15 groups of geometric observations. Across the 432 solids, the software found 66 groups of repeated geometry within families, covering 409 parts. The remaining 23 parts each require their own task in this example. Two additional proposals for shared processes cover parts already counted above.

Consider seals P3, P8 and P65. All three have the same outside diameter, inside diameter and thickness. P65 has a 0.5 mm groove. P3 and P8 belong to batch B003 with 18 flat seals. P65 belongs to B042 with seven grooved seals. Both batches belong to the seal family.

The original discovery pass left nine items for review and preserved the source files. The controlled shoulder experiment uses separate copies with explicit test requirements. **The simulation assumes that an engineer has cleared each proposed group** after checking materials, tolerances, interfaces, customization and tooling. A real production release requires those checks. The agent suggested groups and a sequence. A separate [Python simulation](../scripts/simulate_schedule.py) assigns the times below.

## Shop assumptions

Each row represents one machine. Different machines can work in parallel. Each machine handles one task at a time. These are fixed teaching values, with no transport delays, downtime, breaks or rework.

| Station | Setup in minutes | Minutes per piece |
| --- | ---: | ---: |
| Body | 4 | 2 |
| Neck | 3 | 1 |
| Seal | 2 | 0.5 |
| Lid | 3 | 1 |
| Sleeve | 2 | 1 |
| Engraving | 0 | 1 |
| Assembly and inspection | 0 | 2 |

1. **Queue parts.** In the individual run, each fabrication station takes parts in order ID sequence. In the batched run, the lowest order ID in a group sets its priority. Both runs charge setup for the first task and whenever the shape changes. Adjacent matches reuse the setup.
2. **Release whole batches.** Run time equals piece count times the station's unit time. Every part leaves its batch together. An order is ready when its last required part arrives, including a sleeve for 32 of the 100 orders.
3. **Finish by order.** Engrave the earliest complete kit first, breaking ties by order ID. Each bottle then proceeds to assembly and inspection. Each operation starts at the later of the previous operation's finish and the station's next free time.

## Three orders explain the timing

- **O001.** Body task B002 joins O001, O026, O038, O042 and O098. Four minutes of setup plus five bodies at two minutes each means release at 08:14. The lid finished at 08:08 and both the neck and seal at 08:11. One minute of engraving and two minutes at assembly bring completion to 08:17. Making the first body alone releases it at 08:06.
- **O018.** Engraving ends at 09:21. O065 occupies the assembly bench until 09:23, so O018 finishes at 09:25.
- **O090.** The last body leaves its machine at 13:44. Engraving and assembly finish at 13:47. The body station sets the pace in this run.

The comparison holds equipment, unit times and order quantities constant. The refined CAD recovers the clean reference groups, so these three examples also apply to the original clean run.

## Reproduce the comparison

From the repository root, use Python 3.9 or later. The replay uses the standard library and a recorded input. It runs offline without CAD software or model credentials.

```bash
python3 scripts/compare_refinement.py --out runs/comparison
python3 -m unittest tests.test_compare_refinement tests.test_schedule_100 -v
```

[parts.csv](../demo-data/cad100/parts.csv) contains one row per solid. It preserves the run's order, part and shape IDs, translates the assigned family into an English role, and records batch membership only for groups of type `geometry`. A blank batch means a single part. The station times belong to this simulated shop. A new discovery run may use different labels or memberships.

The script reads [the two geometry assignments and verification report](../demo-data/refinement100/cad/) and writes `batched.csv` and `individual.csv` into each of `before/` and `after/`. It also writes `comparison.json` and `orders.csv`. To inspect or regenerate the actual solids, follow the [full STEP procedure](../README.md#rebuild-from-step). Filter by `station` to read a machine queue. Search `orders` for an ID to trace a bottle. During fabrication, IDs in `orders` and `parts` correspond by position. Each file includes 100 engraving jobs and 100 assembly jobs in addition to fabrication.

## Offline simulator

[Download the offline simulator](../100-bottles-demo.zip?raw=true), unzip it and open `index.html`. For the video, download the [MP4 with English narration and captions](../media/100-bottles-en.mp4?raw=true) separately.

Use **Inspect changes** to see the paired sections for a repaired body. Switch **Before** and **Refined** to update the part assignments and dispatch queues at the current machine settings.

The browser replays the recorded assignment of actual part IDs to orders, roles and matching geometry. For these rotationally symmetric examples, [profiles.json](../demo-data/cad100/profiles.json) records each solid’s radius and height coordinates in millimeters, measured from the STEP assembly. The viewer revolves these profiles to draw the model. Colors and exploded-view distances illustrate the parts. Other shapes would require different rendering.

A lower batch limit splits a matching group in order-number sequence, then queues the smaller lots by their lowest order number. A limit of two gives a first bottle at 08:11 and a last bottle at 15:51 with the original machine times. One-by-one mode uses the very same setup rules. Change setup time, body cycle time or assembly time to rerun the calculation. The software recomputes every start and finish in the browser without another model call.

Select a task bar to follow its first order, or keep following the current order if it belongs to that task. Use the time slider to count completed orders. In the single-order view the chart zooms to the selected order’s work window. The clock still shows factory time.

To rebuild the standalone page and ZIP, run `python3 scripts/build_lab.py`. With a recent Node.js installation, run `node --test tests/lab-schedule.cjs` to compare the schedules for both CAD states and dispatch policies with the recorded CSV files.

For the offline browser test, install Playwright with Chromium and run `node --test tests/lab-browser.cjs`. Alternatively, use `playwright-core` with `CHROME_PATH` set to the Chrome or Chromium executable.
