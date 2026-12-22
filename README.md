# Production Planning for LLM-Generated CAD Variants

A large language model (LLM) can generate a custom product design for each customer. A small manufacturer must turn all those designs into a production plan for the same limited set of machines. Each CAD file describes one product. Only by comparing designs can the shop identify operations that several orders could share.

Consider 100 customers who independently design water bottles and order one each. In the shop modeled here, setting up the body machine takes four minutes. Making a body takes two. Each unnecessary changeover consumes enough time to make two bodies. **Which components can the shop produce together while preserving all 100 designs?**

[Order 001](https://xia12121.github.io/cad-production-sequencing/?order=001) illustrates why the answer depends on the operation. It shares its body with order 026 and its lid with order 003. Grouping whole bottles by body design misses the shared lid. Grouping them by lid design misses the shared body. We therefore group components separately for each operation and retain each part’s order number for assembly.

## 1. Discovering component families from CAD

We model this scenario with [100 synthetic STEP assemblies](examples/synthetic100) produced by a single generator. The agent receives the completed designs without a predefined list of families or nominal dimensions.

The [CAD analysis software](docs/discovery.md) measures 432 solids and groups them into 15 structural patterns based on geometry, proportions and position within each assembly. Position helps distinguish similar shapes. A thin ring beneath a lid suggests a seal, while a wide ring around the body suggests a sleeve.

DeepSeek V4 Pro interprets these observations and infers each group’s likely function. In the recorded run, it identified five component families. Bodies, necks, seals and lids appeared in all 100 orders. Sleeves appeared in 32.

## 2. Geometric compatibility within a component family

A family tells us which parts perform the same function. To decide which can share a setup, we need to examine their geometry. The seals in orders 001, 002 and 015 all have a 48 mm outer diameter, a 44 mm bore and a thickness of 2 mm. The first two are flat. The third has a groove 0.5 mm deep. Comparing only the three overall dimensions would miss that feature.

The [geometry check](manufacturing/step_geometry.py) aligns candidate solids and compares their overlapping volume. The software proposes a batch of identical parts only when their inferred function, geometry and supplied engineering attributes agree. The [recorded analysis](demo-data/cad100/parts.csv) groups 18 flat seals separately from seven grooved seals.

The same comparison guides design refinement. An engineer can check the groove against the mating surface and the customer’s requirements. If the specification calls for a flat seal, the engineer can revise just that component and recheck the fit. An intentional groove remains a distinct design. The analysis flagged nine items for review and left every CAD file unchanged.

## 3. From shared components to a machine schedule

Across all five families, 409 parts fell into 66 groups of repeated geometry. The other 23 parts each required a separate job. The simulation assumes an engineer has verified materials, tolerances, interfaces and tooling for the proposed groups. This gives **89 fabrication jobs for 432 parts**.

DeepSeek recommends shared operations and a sequence. A separate [scheduler](scripts/simulate_schedule.py) assigns start and finish times. Five fabrication stations run in parallel, one per family. The lowest order number in each batch sets its place in the queue. Each station releases the entire batch once processing is complete.

For example, orders 001, 026, 038, 042 and 098 share one body design. The body machine starts at 08:00. After four minutes of setup and ten minutes of processing, it releases all five bodies at 08:14. Each body then rejoins the parts for its own order.

Orders enter the engraving queue as soon as all their parts are ready, then proceed to assembly and inspection. These two stations handle one bottle at a time. Postponing engraving until this stage keeps the five bodies interchangeable during fabrication.

## 4. Effect of batching on total production time

Both simulations start at 08:00 with the same machines, orders and processing times. Each fabrication station requires a setup for its first job and whenever the part geometry changes.

| Production policy | Fabrication jobs | Machine setups | Time to finish all 100 orders |
| --- | ---: | ---: | ---: |
| [One part at a time, by order number](demo-data/cad100/individual.csv) | 432 | 402 | 9 h 43 min |
| [Matching parts in batches](demo-data/cad100/batched.csv) | 89 | 89 | 5 h 47 min |

Because fabrication runs in parallel, the station that finishes last determines when the final set of parts is ready. In both schedules this is the body machine. It spends 200 minutes making 100 bodies, and the last bottle requires three more minutes for engraving and assembly.

Batching reduces the number of setups on the body machine from 95 to 36. The 59 avoided setups save **236 minutes** at four minutes each. This accounts for the full difference between the two schedules.

The result depends on the repeated geometry in this synthetic dataset and the [assumed machine times](docs/scheduling-100.md). Estimating savings for a real shop would require independently designed assemblies, verified process specifications and measured cycle times.

## Reproducing the case study

Open the interactive demo in [English](https://xia12121.github.io/cad-production-sequencing/) or [中文](https://xia12121.github.io/cad-production-sequencing/?lang=zh). Select the body and lid of order 001 to compare their production groups, then trace both parts through the schedule. The [silent video with English captions](https://xia12121.github.io/cad-production-sequencing/?film=1) follows the full example.

To regenerate both schedules from the recorded assignments, run this command from the repository root with Python 3.9 or later. No API key is required.

```bash
python3 scripts/simulate_schedule.py --out runs/cad100
```

The [CAD analysis guide](docs/discovery.md) covers new designs and live DeepSeek runs. A separate [five-bottle study](docs/five-bottle-demo.md) demonstrates a local repair when the target dimension and permission to edit are known.
