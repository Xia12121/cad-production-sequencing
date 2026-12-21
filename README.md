# From STEP files to a production sequence

AI-assisted design enables teams to develop more product variants in less time. Producing that variety in small batches can be costly because each change of tools or fixtures interrupts production, and the setup cost is spread over relatively few units. Scheduling similar products back to back can reduce these interruptions by allowing consecutive jobs to share the same machine setup. We use a two-stage method that first groups products by geometric similarity and then refines the production sequence within each group. In a simulation with 80 designs, this method reduced switches between product families from 57 to 4 and cut estimated changeover time from 122.02 to 35.56 minutes, a **70.9% reduction** compared with the original sequence.

https://github.com/user-attachments/assets/4a5d758d-6c5f-4c5e-a692-d0e1ad2ea88d

[**Watch the full explanation · 3:04**](#how-it-works) · [**Download the overview · 0:54**](overview-1080p.mp4?raw=true) · [**Interactive demo · ZIP**](demo.zip?raw=true) · [**80-job CSV**](samples/eighty/sequence.csv) · [**Numbered STEP files**](samples/eighty/Ordered-STEP.zip?raw=true)

## Try both rounds

1. Extract [demo.zip](demo.zip?raw=true) and open **demo.html** in a desktop browser. Everything runs offline.
2. Select **Group by family**. The 80 silver models move into five rows. Once they settle, color identifies each family. The designs inside each row still follow their original file order.
3. Select **Refine within families**. Watch each row change while the family order stays fixed. Select **Cup lids** to compare both orders side by side, or drag any design in the detail view to rotate it.
4. Select **Export refined CSV** for the 80 jobs in production order. **Replay both rounds** returns to the mixed input and runs the complete animation.

![Silver STEP models group into five families. All five families then undergo a second round of sequencing.](docs/sequence.gif)

| Same 80 jobs | Family changes | Mean match between neighbors | Estimated setup |
|---|---:|---:|---:|
| File order | 57 | 74.26% | 122.02 min |
| Round 1 · Group by family | 4 | 88.39% | 55.02 min |
| **Round 2 · Refine within each family** | **4** | **92.50%** | **35.56 min** |

The second round lowers estimated setup by **35.4% relative to grouping alone**. At the example rate of USD 90 per hour, that is USD 29.19 per 80-job run. These figures compare a model of changeovers on one machine. The [STEP files](samples/eighty/step) are synthetic. Actual savings require measured setup times and shop validation.

## How it works

https://github.com/user-attachments/assets/bba5f219-aafa-4e6d-8cd3-5abcff898c67

[Download the full explanation](explanation-1080p.mp4?raw=true) · [Film chapters and demo guide](GUIDE.md#present-the-demo) · [Equations and implementation](ALGORITHM.md#worked-example-from-the-film)

The animation uses the same meshes, pairwise costs and production order as the interactive demo. Both cuts have on-screen explanations, instrumental music and no narration. **Round 1 begins at 1:29. Round 2 begins at 1:41. All five family sequences play from 2:04.**

### Measure the differences between two designs

The [STEP reader](src/cad.js) converts surfaces to triangles. The [feature extractor](src/optimizer.js) measures 21 shape features, surface area and volume. With 80 parts, there are `80 × 79 ÷ 2 = 3,160` unique pairs.

![The carry loop and flip top differ above the same 90 mm opening. Their weighted geometric match is 96.04%.](docs/lid-comparison.jpg)

For the carry loop lid P-004 and the flip top P-007, the shape match contributes 57.22 points, size contributes 24.35 and compactness contributes 14.47. Their total is **96.04%**. Shape carries 60% of the weight, size 25% and compactness 15%. Size is the square root of surface area. Compactness is volume divided by size cubed.

The demo assumes a six-minute setup at a 0% match. For these lids, that gives about **14 seconds**.

$$
t(i,j)=6\,\text{min}\times(1-S_{ij})=6\,\text{min}\times(1-0.9604)
$$

### Round 1 · Which designs belong together?

[Average-linkage hierarchical clustering](src/groups.js) starts with one group per model. It combines the geometric gap with a comparison of the three sorted bounding-box dimensions. The closest two groups merge, then the planner recomputes their distance to each other group as the mean across all pairs.

$$
d(i,j)=\frac{2(1-S_{ij})+\text{box gap}_{ij}}{3}
$$

The two lids have a geometry gap of 3.96% and a box gap of 0.68%. Their clustering distance is about 2.9%. The angled straw lid has distances of 4.67% and 3.79% to these two lids, giving an average of **4.23%**.

![The tree of 80 designs. Five groups give the highest average silhouette score.](docs/clustering.jpg)

For each candidate cut, the **silhouette score** compares each design's fit with its own group and its nearest other group. Five groups give the highest average score, **0.635**. This sample produces 16 designs per group without a size constraint. The reference labels name the groups after clustering. The demo fixes the order of the five families for both rounds.

### Round 2 · Which part should come next inside a family?

The [family planner](src/family-refine.js) tries all 16 starting designs for each family. It builds a route by repeatedly choosing the unused design with the lowest setup time. It then tests reversing sections of the order, a move called **2-opt**. It also refines the original order.

![Sixteen different cup lids in the refined order. Estimated setup inside this family falls from 10.46 to 6.97 minutes.](docs/lids.jpg)

In the film, the planner reverses three lids. The two links inside the reversed section cost the same in either direction. Only the links at the ends change.

| Cup lid example | Five consecutive jobs | Setup for all 16 lids |
|---|---|---:|
| Before | 066 → 074 → 075 → 077 → 078 | 10.46 min |
| After one reversal | 066 → 077 → 075 → 074 → 078 | 10.01 min |
| After the full search | [See jobs 17–32](samples/eighty/sequence.csv) | **6.97 min** |

The planner compares the original and refined routes in both directions. Dynamic programming picks the lowest total among those candidates, including the **four transitions between families**. The search keeps all 80 designs, makes each once and does not guarantee a global optimum.

| Production positions | Family | After grouping | After refinement |
|---|---|---:|---:|
| 01–16 | Drawer pulls | 10.52 min | 6.30 min |
| 17–32 | Cup lids | 10.46 min | 6.97 min |
| 33–48 | Phone stands | 8.15 min | 4.59 min |
| 49–64 | Desk trays | 7.28 min | 4.49 min |
| 65–80 | Bottles | 11.25 min | 6.80 min |
| 4 transitions | Between families | 7.36 min | 6.40 min |
| **79 transitions** | **Total** | **55.02 min** | **35.56 min** |

Totals use unrounded scores. The model excludes initial setup, machining time, deadlines and capacity constraints.

## Reproduce the result

Run from the repository root with Node.js 20 or later. The CLI and unit tests need no package installation.

```sh
node sequence.js samples/eighty/step --families \
  --family-order P-001,P-004,P-009,P-002,P-012 --copy-step --out family-plan
node --test tests/*.test.js
```

Each ID in `--family-order` identifies a group by one of its members. It leaves the choice of starting job open. The command produces `family-plan/sequence.csv`, `family-plan/plan.json` and `family-plan/ordered/`. The [bundled export](samples/eighty/Ordered-STEP.zip?raw=true) also includes the synthetic design names.

For your own files, run `node sequence.js path/to/step --families --copy-step --out my-plan`. Omitting `--family-order` uses the order in which groups first appear. An optional [process table](GUIDE.md) can supply known family assignments.

The companion **planner.html** in the same ZIP supports [STEP imports](GUIDE.md#use-a-new-batch), the original 35-part benchmark, cost settings and [continuous production across batches](GUIDE.md#plan-batches). Those tools can be used separately from the 80-part demonstration.

[Rebuild the animation](GUIDE.md#rebuild-the-film) · [Technical notes](ALGORITHM.md) · [Third-party credits](GUIDE.md#files-and-credits)
