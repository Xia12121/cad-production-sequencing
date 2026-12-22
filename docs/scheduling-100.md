# How 100 bottle designs reach the assembly bench

At 08:00, all 100 orders are ready to start. Each customer wants one bottle. In the simulated shop, batching finishes the last bottle **3 hours 56 minutes earlier**. The first customer waits **8 minutes longer**.

| Dispatch policy | Fabrication tasks | Machine setups | First bottle | Last bottle | Elapsed time |
| --- | ---: | ---: | ---: | ---: | ---: |
| [One part at a time](../demo-data/cad100/individual.csv) | 432 | 402 | 08:09 | 17:43 | 9 h 43 min |
| [Group compatible parts](../demo-data/cad100/batched.csv) | 89 | 89 | 08:17 | 13:47 | 5 h 47 min |

## What the CAD analysis found

A recorded DeepSeek V4 Pro run on 100 synthetic STEP assemblies identified five component families from 15 groups of geometric observations. Across the 432 solids, the software found 66 groups of repeated geometry within families, covering 409 parts. The remaining 23 parts each require their own task in this example. Two additional proposals for shared processes cover parts already counted above.

Consider seals P3, P8 and P65. All three have the same outside diameter, inside diameter and thickness. P65 has a 0.5 mm groove. P3 and P8 belong to batch B003 with 18 flat seals. P65 belongs to B042 with seven grooved seals. Both batches belong to the seal family.

The run left nine items for review and changed no CAD files. **The simulation assumes that an engineer has cleared each proposed group** after checking materials, tolerances, interfaces, customization and tooling. A real production release requires those checks. The agent suggested groups and a sequence. A separate [Python simulation](../scripts/simulate_schedule.py) assigns the times below.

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

The comparison holds equipment, unit times and order quantities constant. A rush order could justify a smaller first batch. Its effect on the full schedule would need another simulation.

## Reproduce the comparison

From the repository root, use Python 3.9 or later. The replay uses the standard library and a recorded input. It runs offline without CAD software or model credentials.

```bash
python3 scripts/simulate_schedule.py --out runs/cad100
python3 -m unittest tests.test_schedule_100 -v
```

[parts.csv](../demo-data/cad100/parts.csv) contains one row per solid. It preserves the run's order, part and shape IDs, translates the assigned family into an English role, and records batch membership only for groups of type `geometry`. A blank batch means a single part. The station times belong to this simulated shop. A new discovery run may use different labels or memberships.

The script writes `batched.csv` and `individual.csv`. Filter by `station` to read a machine queue. Search `orders` for an ID to trace a bottle. During fabrication, IDs in `orders` and `parts` correspond by position. Each file includes 100 engraving jobs and 100 assembly jobs in addition to fabrication.

## Interactive simulator

[Launch the online demo](https://xia12121.github.io/cad-production-sequencing/) or [download the simulator](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/100-bottles-demo.zip), unzip it and open `index.html`. It works offline. To use the video offline, download the [captioned MP4](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/media/100-bottles-en.mp4) separately.

The browser replays the recorded assignment of actual part IDs to orders, roles and matching geometry. For these rotationally symmetric examples, [profiles.json](../demo-data/cad100/profiles.json) records each solid’s radius and height coordinates in millimeters, measured from the STEP assembly. The viewer revolves these profiles to draw the model. Colors and exploded-view distances illustrate the parts. Other shapes would require different rendering.

A lower batch limit splits a matching group in order-number sequence, then queues the smaller lots by their lowest order number. A limit of two gives a first bottle at 08:11 and a last bottle at 15:51 with the original machine times. One-by-one mode uses the very same setup rules. Change setup time, body cycle time or assembly time to rerun the calculation. The software recomputes every start and finish in the browser without another model call.

Select a task bar to follow its first order, or keep following the current order if it belongs to that task. Use the time slider to count completed orders. In the single-order view the chart zooms to the selected order’s work window. The clock still shows factory time.

To rebuild the standalone page and ZIP, run `python3 scripts/build_lab.py`. With a recent Node.js installation, run `node --test tests/lab-schedule.cjs` to compare all 921 jobs in the standard scenarios with the recorded CSV files.

For the offline browser test, install Playwright with Chromium and run `node --test tests/lab-browser.cjs`. Alternatively, use `playwright-core` with `CHROME_PATH` set to the Chrome or Chromium executable.
