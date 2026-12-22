# Manufacturing Agent

## 100 bottles. One factory.

A hundred customers each order a different bottle. Which parts can share a production run, and when will the last bottle leave the shop?

**[Launch the interactive demo](https://xia12121.github.io/cad-production-sequencing/)** · **[中文演示](https://xia12121.github.io/cad-production-sequencing/?lang=zh)** · [Watch the silent film · 5:41](https://xia12121.github.io/cad-production-sequencing/?film=1)

[Offline simulator](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/100-bottles-demo.zip) · [Download MP4](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/media/100-bottles-en.mp4) · [English SRT](media/100-bottles-en.srt)

Select a part on the 3D model, then change the batch size to recalculate all seven machine queues. The simulator runs in your browser without an API key or sign-in. For offline use, unzip the download and open **index.html**.

[![Explore an exploded 3D bottle, select a batch and follow it through seven machine queues.](docs/production-simulator.jpg)](https://xia12121.github.io/cad-production-sequencing/)

### Try three experiments

1. **Follow order 001.** Select the body, then the lid. Each shares a batch with four different orders. Select **Order 001** on the machine schedule and press play. The lid arrives at 08:08. Why does engraving wait until 08:14?
2. **Compare the seals.** Open **How it works → Compare two seals**. P3 and P65 have the same outer diameter, bore and thickness. A 0.5 mm groove changes which batch each can join.
3. **Test a rush order.** Move **Max batch size** from 18 to 2. Compare the first and last finish times. Try **One by one**, change the machine times, or export your schedule as CSV. **Reset** restores the assumptions in the film.

The [13-chapter film](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/media/100-bottles-en.mp4) has embedded English captions and no audio track. Jump to **01:22** for the seal comparison, **03:45** for the first bottle, or **04:41** for the full machine schedule.

### What the agent found

The software measured **432 solids** in [100 synthetic STEP files](examples/synthetic100) and condensed the observations into 15 groups. DeepSeek inferred five functional families from the geometry and assembly context. The software found 66 groups of repeated shapes, covering 409 parts. Another 23 parts appear once each. A groove just 0.5 mm deep is enough to separate two otherwise similar seals.

The recorded run left nine items for engineering review and preserved every original design. See [how the agent uses CAD evidence](docs/discovery.md) and the [recorded part assignments](demo-data/cad100/parts.csv).

### What the simulated factory added

For this exercise we assume engineering approval and assign processing times to seven stations. A [separate scheduler](scripts/simulate_schedule.py) calculates start and finish times. In this simulation, batching saves **3 hours 56 minutes** overall but delays the first bottle by **8 minutes** because all five bodies in its batch have to finish together.

| Same 100 orders, starting at 08:00 | Setups | First bottle | Last bottle |
| --- | ---: | ---: | ---: |
| Make parts in order number sequence | 402 | 08:09 | 17:43 |
| Group matching parts into 89 batches | 89 | 08:17 | 13:47 |

Reproduce both schedules offline from the recorded parts with Python 3.9 or later. The script uses only the standard library.

```bash
python3 scripts/simulate_schedule.py --out runs/cad100
```

To analyze the CAD files, follow the [installation steps](#run-the-agent) and run the local inspection below. The [discovery guide](docs/discovery.md) also covers the optional live DeepSeek analysis, data sent to the API and engineering review.

```bash
./agent run examples/synthetic100 --inspect-only
```

## Five-bottle repair demo

The original offline replay follows a separate example with five named designs and 500 bottles. It uses a fixed template to demonstrate a repair decision.

**[Download the offline demo](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/demo.zip)** · [中文指南](docs/guide.zh-CN.md) · [Five tool calls](demo-data/step-demo/trace.jsonl) · [Production sequence](demo-data/step-demo/sequence.csv)

Five orders call for 100 bottles each. The travel bottle has a **62.7 mm** neck, but its lid and seal require **63 mm**. Can the agent fix the mismatch while preserving the customer's flip lid and powder coat? What happens if the customer explicitly locks the neck?

Unzip the download and open **`demo.html`** in a browser. Select bottle C, switch to the exploded view and step through the five recorded DeepSeek calls. Choose **Locked neck** to see the two-order case that stops for human review. The English and Chinese replay works offline without an API key. The 3D previews illustrate the design parameters. The archive also includes the original STEP assemblies and the repaired C model.

![Exploded views of the five bottle assemblies, grouped into two body sizes](docs/bottle-step.jpg)

### Who decides what in the five-bottle replay?

| Round | Recorded action | What the software controls |
| --- | --- | --- |
| 1 · Inspect | DeepSeek calls `inspect_orders`. | CadQuery reads five named STEP files, checks the templates and measures 79 solids. |
| 2 · Group | DeepSeek calls `discover_families`. | Python groups A, B and C together, groups D and E together, and flags C for exceeding the ±0.1 mm tolerance. |
| 3 · Check | DeepSeek asks for evidence on C. | The tool returns the customer brief, interface measurements, edit permissions and two eligible references, A and B. |
| 4 · Repair | DeepSeek chooses repair and names A as the reference. | The tool enforces C's declared 63 mm target, rebuilds C and checks the remaining parts. Either eligible reference would give the same geometry. |
| 5 · Plan | DeepSeek triggers production planning. | Python batches compatible parts and sequences operations for 500 finished bottles. |

Compare the [original C](examples/step/C-before.step), [interface close-up](docs/bottle-fit.jpg), [repair evidence](demo-data/step-demo/refinement.json) and [verified C](demo-data/step-demo/C-after.step). In the [locked case](demo-data/lock-check/), the code disables repair and DeepSeek requests review in round four. The batch receives no production plan.

### What changed in the five-bottle schedule?

| Strategy | Simulated setup time |
| --- | ---: |
| Finish each order separately | 348 min |
| Batch compatible parts by operation | 162 min |
| Also reorder batches within each operation | 159 min |

The planner creates **21 operation batches**. Grouping screw lids together and flip lids together saves the last three minutes. Most of the difference comes from the assumed 12-minute reset between operations on a single line. See the [planning assumptions](docs/planning.md) and [full comparison](demo-data/step-demo/plan.json).

The [rules-only run](demo-data/rules/) produced the same repair record and production sequence. This example demonstrates how the model uses constrained tools. The timing comparison measures scheduling strategies.

## Run the agent

Tested on Linux x86-64 with Python 3.12 and CadQuery 2.6.1. Install Git and either uv or Python 3.12 with venv support. The initial setup downloads the [pinned dependencies](requirements.lock).

```bash
git clone https://github.com/Xia12121/cad-production-sequencing.git
cd cad-production-sequencing
./scripts/setup.sh
```

Start with the local policy. This command reads the five supplied STEP files and requires no model credentials.

```bash
./agent run examples/from_step.json --policy rules --out runs/local
.venv/bin/python scripts/check_run.py runs/local
```

Open `runs/local/report.html` and inspect `verified/`, `bom.json` and `sequence.csv`. Use a fresh output directory for each run or omit `--out` to generate a timestamped directory.

### Live DeepSeek run

Set `DEEPSEEK_API_KEY` in your shell and run the following command. The default model is `deepseek-v4-pro`. Live calls incur API charges. The API receives tool definitions, order identifiers, measurements, relevant customer requests, locks and candidate references. STEP files and the run database stay local. Review any sensitive order data before running.

```bash
./agent run examples/from_step.json --out runs/deepseek
```

Use [examples/locked.json](examples/locked.json) for the review case. A hold returns exit code 2. Check `status.json` for the outcome and `trace.jsonl` for the sequence of calls.

### Other experiments and checks

```bash
# Scan 20 anonymous STEP designs locally without modifying geometry.
./agent scan examples/blind20

# Evaluate an optional change to a shared interface without applying it.
./agent run examples/feedback.json --policy rules

# Run tests and rebuild the offline replay from the included records.
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/build_demo.py
```

The editable example supports one family of parameterized cylindrical bottles. [Anonymous STEP analysis](docs/step.md) is read-only. All orders and costs are illustrative. Actual sealing, thread fit, safety and factory performance require independent engineering validation.
