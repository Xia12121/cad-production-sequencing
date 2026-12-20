# Demo and developer guide

The two-round demonstration starts with **80 unique synthetic STEP designs**. The companion planner also accepts imported CAD files and includes the earlier 35-design benchmark. Both HTML files run offline.

## Present the demo

Play the [3 minute 4 second walkthrough](explanation-1080p.mp4?raw=true) or the [54-second overview](overview-1080p.mp4?raw=true). Both films use English labels, instrumental music and no narration. The [worked example](ALGORITHM.md#worked-example-from-the-film) shows the calculations.

| Time in the walkthrough | What to watch |
|---|---|
| 0:00–0:11 | Count 3,160 unique pairs of 80 STEP designs. |
| 0:11–0:18 | Measure surface area, volume and 21 features of a triangular mesh. |
| 0:18–0:33 | Weight three partial matches to get a 96.04% similarity. |
| 0:33–0:43 | Convert the 3.96% gap to about 14 seconds of estimated setup. |
| 0:43–0:57 | Combine geometric and bounding-box distances. |
| 0:57–1:08.5 | Average distances from the straw lid to a pair of lids. |
| 1:08.5–1:19 | Compare the carry loop with 15 other lids and the nearest other family. |
| 1:19–1:29 | Select the five-group cut with the highest mean silhouette score. |
| 1:29–1:41 | **Round 1.** Group similar models, then reveal the five family colors. |
| 1:41–1:51 | **Round 2.** Compare starting jobs within the cup lid family. |
| 1:51–2:04 | Reverse three jobs and compare the two links that changed. |
| 2:04–2:34 | Watch all five families reorder independently, six seconds each. |
| 2:34–2:44 | Read the production sequence from positions 01 through 80. |
| 2:44–2:54 | Compare the 79 transitions for all three orders. |
| 2:54–3:04 | See all 16 finished lids and the final setup estimate. |

Extract [demo.zip](demo.zip?raw=true) and open **demo.html**. Select **Group by family**, then **Refine within families**. Choose any row to compare both orders or any part to inspect its incoming setup. Drag a model to rotate it. **Export refined CSV** writes one row per job. **Replay both rounds** returns to the mixed input before moving through the two stages. With reduced motion enabled, switching is immediate.

The film and browser use the same [80 STEP files](samples/eighty/step). The [sample CSV](samples/eighty/sequence.csv) includes paths to the [ordered model copies](samples/eighty/Ordered-STEP.zip?raw=true). Its 79 setup values cover 75 transitions within families and four between them. For independent groups of other sizes, use the command-line planner below.

![80 numbered jobs in five rows with before and after estimates](docs/family-order.jpg)

## Import and batch planner

Open **planner.html** from the same ZIP or follow **Open STEP import and batch planner** from the main demo. This companion app supports the original 35-design example, local imports, cost adjustments and repeated production. The rest of this section describes that smaller benchmark.

Select **Compare orders** on the 35-model STEP demo to compare four plans. The common bar scale lets you see how much each transition contributes. Select a bar to inspect the pair. Close the comparison to return to the production sequence.

1. The demo opens in **Original** with 35 silver models in input order. There are 25 changes of part family.
2. Select **Optimized**. All models stay silver while moving. Once the last model lands, the five groups gain color. The sequence has four family changes and mean similarity between neighbors increases from 72.08% to 89.31%. Choose **Original** to reset. With reduced motion enabled, the switch is immediate.
3. Select **Cup lid** below the grid. Compare the carry loop with the flip top and switch to the angled straw or dome. Use **Swap** to change the reference model.
4. Select a tile. Drag to rotate, scroll to zoom and click the bottom of **Part details** to inspect the changeover. The first job shows its transition to the second. Other jobs show the transition from the preceding job.
5. Choose **Play sequence** or use the arrow keys. Select the list icon to review the ordered jobs.
6. Under **Export sequence**, choose **Numbered models ZIP**. It contains the original CAD files with a three-digit prefix plus a CSV and JSON plan. Export follows the current view, so choose Optimized first. An example is included in [Ordered-STEP.zip](Ordered-STEP.zip?raw=true).

For a second scenario, open the **STEP demo** menu under **Input batch** and choose **Demo with process data**. This adds synthetic shop attributes. A fixture change may now matter more than a small geometric difference.

The default planner uses geometric features only. The colored groups are inferred separately from unlabeled geometry. Reference names are attached only when all members of one group share that family name. The demo does not prescribe a batch size or give the target groups to the optimizer.

## Plan batches

Watch the [56-second batch planning film](batches-1080p.mp4?raw=true), then select the geometry-only **STEP demo** and open **Plan batches**. A **search round** tries to improve one order. A **batch** adds one copy of each input part to production. Leave **Search rounds** at 6 and **Batches** at 3 for the film example. Both controls accept 1–12. The result is `35 × 3 = 105` jobs.

1. In **1. Refine one batch**, watch the order change. Select **Pause** or click any row to inspect the jobs. **Setup** gives estimated minutes for one batch. **Saved** compares that row with the previous round. Here round 5 reaches 21.81 minutes and round 6 finds no further saving. With reduced motion enabled, the view opens on the final round.
2. Set **Search rounds** to 2, then back to 6. Watch the estimate for all three batches change while the job count stays at 105. Clicking a row only previews that round. The selector determines how many rounds the planner can use for export.
3. Open **2. Connect batches**. Choose **Repeat** and click the second batch to inspect jobs 35 and 36. The change from bottle P-019 to drawer pull P-005 adds 1.85 minutes. Choose **Connected**. The middle batch now runs in reverse, so job 36 is another P-019. Click batch 3 to see the matching pair of P-005 jobs at the next join.
4. Compare the totals at the top. **File order** takes 173.05 estimated minutes. **Repeat forward** takes 69.14. **Connected plan** takes 65.44. The 3.70-minute difference between the last two plans comes from reusing the setup at both joins. This assumes an uninterrupted run on one machine.
5. In **Connected**, save the **CSV** or **JSON**. With source models available, **Models ZIP** includes a numbered file for every planned job plus `sequence.csv` and `plan.json`. See the [sequence for three batches](samples/three-batches.csv). For large downloads, use `--copy-step` in the CLI. The browser builds an uncompressed ZIP32 file in memory with a size limit below 4 GiB.

The browser repeats the current input batch, including any imported process data. Changing the batch count to 1 removes all joins. The dialog plans independently of the **Original** or **Optimized** selection in the main view. To connect different batches in a fixed order, use [the CLI](#search-rounds-and-consecutive-batches). The [algorithm walkthrough](ALGORITHM.md#search-rounds-and-batch-boundaries) explains the search, the setup assumption and the choice of endpoints.

## Designs in the sample

In the 35-design companion sample, the optimized order places each family in one uninterrupted run. The numbers below are **positions**, independent of the anonymous P-001 to P-035 file IDs.

| Positions | Family | Design variations |
|---|---|---|
| 01–07 | Drawer pull | Arched, twin-rail, scalloped and recessed grips |
| 08–14 | Cup lid | Sip rim, slide lock, carry loop, flip top, angled straw, dome and twist grip |
| 15–21 | Phone stand | Openwork, forked, solid and curved backrests |
| 22–28 | Desk tray | Curved dividers, molded wells, grid pockets and pen channels |
| 29–35 | Bottle | Refill jug, pocket flask, squeeze bottle, dispenser and other neck profiles |

The seven cup lids share a 90 mm socket. The carry loop at position 10 and the flip top at position 11 have 96.04% geometric similarity under this score. The design names and position numbers do not enter the calculation. The bottles model exterior volumes, the lid mechanisms have fixed poses and each file contains one concept solid. These are geometry examples without production tolerances or working assemblies.

![Seven cup lid designs in production order](docs/lids.jpg)

## Interpret the results

The model scores changes between jobs. The default geometry-only score is six minutes times geometric distance, priced at $90 per hour. This gives **56.96 → 21.81 illustrative minutes** and **$85.44 → $32.72** for this batch. The dollar and time reductions are both rescalings of the same score. They do not establish a factory saving. Changing the rate only rescales cost. Multiplying the sole geometry weight by a positive constant leaves the order unchanged.

For deployment, estimate weights from observed changeovers on the intended machine and validate the proposed jobs with the shop. The planner omits initial setup, cutting time, eligibility, precedence, due dates and parallel machines. A STEP file alone cannot establish which material, fixture, tools or routing will be used. The result is an order for review, with no CNC instructions.

[ALGORITHM.md](ALGORITHM.md) describes the geometric features, multi-start nearest-neighbor search, 2-opt and the 30-shuffle benchmark.

## Use a new batch

Choose **Import parts**. Select 2–300 STEP/STP files or a folder. One file represents one job, including a file with multiple bodies. Standalone filenames must have unique stems. Explicit selections use the order provided by the file picker. Folders use natural path order. STEP units are converted to millimeters. STL is also supported and assumed to be in millimeters. The browser processes everything locally and discards imported data on reload.

For unlabeled imports, average-linkage clustering assigns up to eight display colors. It uses geometric distance and the three sorted dimensions, with the mean silhouette score selecting a cut. This grouping is independent of the sequence optimizer. The example uses known family names for display and validation only.

**EvolveCAD folders.** Select the tasks folder of a single stage, or its immediate parent. A typical input looks like this.

```text
tasks/
  part_001/
    result.json
    check.json
    attempt_01/model.step
    attempt_02/model.step
  part_002/
    ...
```

The importer resolves `result.json → final.step_file` inside the matching task, even if the absolute prefix has changed. Each task supplies at most one job. A present `check.json` must have `strict_success: true`. Version tampering, invalid reports, missing final files and ambiguous attempts are flagged. Without a check, a recorded failure or non-OK run status is skipped. With no result file, a unique model may be used with a warning. Review the import notes and the job count before export. No agent-generated Python runs.

**Optional table.** To add process information, select a CSV or JSON table alongside the model files. Table IDs match model stems or task IDs, and its row order supplies the original sequence. With folder imports, use the CLI option `--table` for this join. A table can also be used alone, in which case previews show labeled bounding boxes. The batch menu saves an input CSV.

| Field | Meaning |
|---|---|
| id | Unique job identifier |
| x, y, z | Required positive dimensions in mm. JSON also accepts a dimensions array. |
| volume, area, holes | Optional mm³, mm² and nonnegative integer count |
| family, material, fixture | Optional labels, matched exactly |
| tools | Tool names separated by a vertical bar, or a JSON array |

When models are supplied their measured geometry takes priority. Volume is left unknown when a closed, consistently oriented triangle surface cannot be established and no value is provided. Use the numerical fields in the CSV for calculations. The UI rounds for display.

## Run from code

### Refine within families

Use Node.js 20 or newer. The following reproduces the two-round animation from raw STEP files.

```sh
node sequence.js samples/eighty/step --families --family-order P-001,P-004,P-009,P-002,P-012 --copy-step --out family-plan
```

- `--families` groups by geometry or uses the `family` column of an optional process table. Supply a family for every job or leave the field empty for all jobs.
- `--family-order` sets the order of the groups using one ID in each group. A representative identifies a family without prescribing a first job. Omit this option to use each group's first appearance.
- The planner groups the inputs in file order, refines each group and counts the transitions between groups. The `families` field of `plan.json` records both stages and each family's before and after values. The raw STEP command uses neutral group names. The downloadable sample adds reference names for readability.
- Use family sequencing separately from the `--rounds`, `--batches` and `--next` options for continuous production. Those options run the unrestricted search in each batch.

### Unrestricted search

Node.js 20+ is recommended. The CLI and tests need no package installation. Run from the extracted project directory with a fresh output path.

```sh
node sequence.js samples/step --out result --copy-step
node sequence.js samples/step --table samples/batch.json --out result-with-process
node sequence.js path/to/tasks --out production-review --copy-step
node scripts/evaluate.js
node --test tests/*.test.js
```

The CLI writes `sequence.csv`, `plan.json` and optionally `ordered/`. The original models are untouched. CLI runs on the plain STEP folder do not have the reference family labels available to the demo. The optimized job IDs and geometry scores match.

An optional `--settings weights.json` overrides individual values. Geometry, material, fixture and tools are time coefficients in minutes. Rate is USD per hour.

```json
{"geometry":6,"material":10,"fixture":8,"tools":5,"rate":90}
```

### Search rounds and consecutive batches

The first command limits the search to four rounds for one batch. The second reproduces the 105-job example and copies the models. In the third command, replace the example paths with three different input folders in production order.

```sh
node sequence.js samples/step --rounds 4 --out search-only
node sequence.js samples/step --rounds 6 --batches 3 --out three-batches --copy-step
node sequence.js path/to/batch-a --next path/to/batch-b --next path/to/batch-c --rounds 8 --out mixed --copy-step
```

| Option | Effect |
|---|---|
| `--rounds R` | Run 1–12 search rounds per input. Used alone, this plans one batch. Batch plans default to six rounds. |
| `--batches B` | Produce the same input 1–12 times in total. |
| `--next INPUT` | Append a model folder or CSV/JSON batch. Repeat up to 11 times for 12 batches total. Use separately from `--batches`. |
| `--table FILE` | Optionally attach metadata to models. For multiple inputs, supply one table per model folder in input order or omit this option. |
| `--copy-step` | Copy one uniquely numbered file per job into `ordered/`. Every input must be a model folder. |

Each input needs 2–300 eligible jobs. The largest plan has 3,600 jobs. The planner can reorder jobs inside each batch and must finish that batch before the next starts. With all three planning flags omitted, the CLI keeps the original single-batch search and report format.

### Read the connected plan

The browser saves `connected-sequence.csv` and `connected-plan.json`. The CLI and ZIP use `sequence.csv` and `plan.json`. The connected plan contains all jobs, including consecutive copies of the same part.

- **CSV** has one row per job. `sequence` counts across the run. `position` restarts at 1 in each `batch`. `occurrence` uniquely identifies a job even when part IDs repeat. For example, `B02-001` is the first job of batch 2. Its `previous_occurrence` is `B01-035` in the sample. The `boundary` flag marks a join even when `setup_min` is zero. The first job starts with zero setup. The final row gives the cumulative setup minutes and USD cost. `output_file` points to the numbered copy when included.
- **JSON search history** records the settings, batch and round counts, and the complete winning ID order, method and minutes for each round. `trace` shows the first input. `traces` holds one history per input, and the zero-based `batchTraceIndices` links batches to their histories. The repeated example uses `[0, 0, 0]`.
- **JSON totals** compare `baseline` (file order), `repeat` (each batch optimized independently and run forward) and `best` (connected). Each includes `withinMinutes`, `boundaryMinutes`, total `minutes`, `cost`, `familyChanges` and `jobs`. Family changes are `null` if any job lacks a label. Each entry in `blocks` identifies the chosen round, direction, first and last IDs, internal minutes, incoming join and cumulative minutes through that batch. The `parts` array lists the connected jobs in execution order.

Run `node --test tests/rounds.test.js tests/runs.test.js tests/runs-cli.test.js` to check the search steps, joins, exports and CLI limits.

## Rebuild

Run these commands from the repository root to refresh geometry caches, both HTML apps, the offline ZIP, the 80-job CSV and its numbered STEP archive. Omit the first two commands when using the supplied caches.

```sh
node scripts/cache-step.js
node scripts/cache-step.js --eighty
python3 scripts/build.py
python3 scripts/package_families.py
```

To generate the CAD models again, use Python 3.12 and CadQuery 2.6.1. Run `python scripts/generate_parts.py`, then `python scripts/build.py --geometry` for the original 35. Run `python scripts/generate_eighty.py` to keep those 35 designs and add 45 different parts. Refresh both caches and rebuild as above. The generator verifies each new solid before and after STEP export.

Run `node --test tests/*.test.js` for the Node.js checks. Browser tests require Playwright Core and a local Chrome installation. Run `node tests/families-browser.cjs`, `node tests/browser.cjs` and `node tests/runs-browser.cjs` with playwright-core on the Node module path.

## Rebuild the film

The 1080p MP4 files in the repository need only a video player. The following instructions generate 1440p masters of the two single-batch films locally and recreate the sharing copies. Re-rendering the 3D films uses macOS, a Metal GPU supporting ray tracing, Xcode Command Line Tools and Python 3.12. The interactive demo and command-line planner run independently of this renderer.

```sh
python3.12 -m venv .venv-film
.venv-film/bin/python -m pip install -r scripts/film/requirements.txt
.venv-film/bin/python scripts/film/render.py
.venv-film/bin/python scripts/film/share.py
.venv-film/bin/python scripts/film/preview.py
.venv-film/bin/python scripts/film/render.py --explain
.venv-film/bin/python scripts/film/share.py --explain
.venv-film/bin/python tests/families-film.py --master
.venv-film/bin/python tests/families-film.py
```

Both films use Node.js to read the CAD feature and grouping traces. The renderer loads meshes from `samples/eighty/meshes.json`. The [family trace](scripts/film/family_trace.cjs) runs the same planner as the browser. The [instrumental score](scripts/family_score.py) extends the original arrangements. The film tests check the audio against these stereo tracks, compare the on-screen figures with the current plan and verify the timing of the color reveal.

The default output is 2560 × 1440 H.264 at 60 fps with 48 kHz AAC stereo. Each part keeps its proportions. The camera reframes parts in the worked examples. The synthetic storyboard assumes five families of 16. Use the CLI for arbitrary partitions. Append `--width 960 --ss 1 --samples 3 --fps 30 --output build/preview.mp4` for a quick preview or `--still 22.5 --output build/groups.png` for one still. Set `FFMPEG` to use another FFmpeg executable with libx264 and AAC.

[Motion planning](scripts/film_motion.py) supplies smooth 3D paths. The models complete the first pass at 18.6 seconds in the short film and 95.6 seconds in the explanation. A wave of color starts 0.6 seconds later. Each family then gets its own second pass.

To render and check the separate 56-second film, use the same Python environment and Node.js. The renderer reads the six-round, three-batch result from `src/runs.js`.

```sh
.venv-film/bin/python scripts/film/batches.py
.venv-film/bin/python tests/batches-film.py
```

## Files and credits

The two-round demo uses [src/family-refine.js](src/family-refine.js) with [src/families.js](src/families.js). The shared sequence optimizer is in [src/optimizer.js](src/optimizer.js). [src/groups.js](src/groups.js) groups unlabeled imports for display. [src/cad.js](src/cad.js), [src/importer.js](src/importer.js) and [src/batch.js](src/batch.js) prepare the inputs. [src/report.js](src/report.js) and [src/zip.js](src/zip.js) produce the sequence and archive. [sequence.js](sequence.js) is the command-line entry point.

[src/runs.js](src/runs.js) connects the batches and builds the multi-batch reports. [src/runs-panel.js](src/runs-panel.js) presents the round history, the joins and the connected exports in the browser.

The unmodified [occt-import-js 0.0.23](https://github.com/kovacsv/occt-import-js/tree/c2148e54b456b571238d35cac037d304053d64b2) reader and its bundled Open CASCADE WebAssembly build are distributed with their LGPL notices in `vendor/`. [Inter](https://github.com/rsms/inter) is bundled as a Latin variable font under the SIL Open Font License. See `vendor/license.*.txt`. Replace the corresponding vendor files and rebuild to use a compatible alternative build.
