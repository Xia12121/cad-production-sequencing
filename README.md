# From STEP files to a production sequence

Which part should a machine make next? This demo compares **35 different STEP models** and finds an order that keeps similar parts together. In one batch, the machine changes product families **4 times instead of 25**. Across three batches, choosing where each batch starts saves another **3.70 estimated setup minutes**.

https://github.com/user-attachments/assets/d64d1e79-15a8-4e5a-89a0-df86b27b6a38

[**Interactive demo · ZIP**](demo.zip?raw=true) · [**Three batches · 0:56**](#plan-several-batches) · [**How it works · 2:34**](explanation-1080p.mp4?raw=true) · [**Overview · 0:34**](overview-1080p.mp4?raw=true)

All three 1080p films use on-screen explanations and instrumental music without narration.

## Try it in a browser

1. Download [demo.zip](demo.zip?raw=true), extract it and open **demo.html** in a desktop browser. It runs offline.
2. Select **Optimized** to rearrange the parts. Choose **Cup lid** to inspect seven different designs.
3. Open **Compare orders** and click a bar to see the two parts behind that changeover.
4. For one batch, choose **Export sequence → Numbered models ZIP** to get the STEP files in production order, a [CSV](sequence.csv) and a JSON plan. [Download the sample output](Ordered-STEP.zip?raw=true).
5. For repeated production, select **Plan batches**. Set **Search rounds** and **Batches** independently from 1 to 12. Select a round to inspect its order, then open **Connect batches** to compare schedules and export all jobs.

## Plan several batches

**What happens after job 35?** If the last part is a bottle, the machine can keep its setup by starting the next batch with the same bottle.

https://github.com/user-attachments/assets/5b728a60-96b8-4333-b8c8-1355c1502a3d

[Download the 56-second film](batches-1080p.mp4?raw=true) · [Inspect the 105-job sequence](samples/three-batches.csv) · [Follow the demo step by step](GUIDE.md#plan-batches)

### Refine the order of 35 jobs

Each **search round** tries to lower the setup estimate for the same 35 jobs. The planner keeps the best order it has found. It tries different starting parts, reverses sections of the order, then tests moving one job at a time.

| Estimated setup | Input | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Round 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Minutes per batch | 56.96 | 23.92 | 23.13 | 22.73 | 22.45 | **21.81** | **21.81** |

Round 6 finds no further saving. More rounds can help on other inputs, but the search does not guarantee a global minimum.

### Connect three batches to make 105 jobs

Each **production batch** adds another 35 jobs. The planner counts 34 changes within each batch plus the two joins between batches, for **104 transitions** in total.

$$
T_{\text{total}} = T_{\text{within batches}} + t(35,36) + t(70,71)
$$

Here $t(i,j)$ is the estimated setup time from job $i$ to job $j$. Repeating the best order creates two bottle-to-drawer-pull changes. Running the middle batch backwards makes jobs 35 and 36 the same bottle, then jobs 70 and 71 the same drawer pull. All four jobs still run.

![Three rows run forward, reverse and forward. The first join keeps bottle P-019 on both sides.](docs/connected.png)

| Plan for 105 jobs | Family changes | Setup at both joins | Total estimated setup |
|---|---:|---:|---:|
| Original file order three times | 75 | 2.17 min | 173.05 min |
| Repeat the best single-batch order | 14 | 3.70 min | 69.14 min |
| **Forward → reverse → forward** | **12** | **0.00 min** | **65.44 min** |

The extra **3.70 minutes** assume symmetric setup times and no mandatory reset between identical jobs. The figures are estimates for synthetic parts on one machine. They exclude machining time.

For batches with different contents, the [planner](src/runs.js) compares forward and reverse orders from every round. It uses [dynamic programming](ALGORITHM.md#search-rounds-and-batch-boundaries) to find the least costly combination among these candidates while keeping the requested batch order.

## What changes when we reorder the same parts?

![35 silver STEP models move from file order into production order. After they settle, five colors reveal the groups.](docs/sequence.gif)

The models stay silver until the last one lands. Each color then marks one continuous run of related designs.

| Production order | Family changes | Mean match between neighbors | Estimated setup |
|:---|---:|---:|---:|
| Original file order | 25 | 72.08% | 56.96 min |
| Group similar parts and preserve file order inside each group | 4 | 86.79% | 26.95 min |
| Always take the nearest unused part, starting at P-001 | 5 | 88.28% | 23.92 min |
| **Try all 35 starts and refine with 2-opt** | **4** | **89.31%** | **21.81 min** |

**Why does the order inside a group matter?** The second and fourth plans both change families four times. The fourth saves another **5.14 estimated minutes** because it also chooses which designs sit next to each other.

> The 35 STEP models are synthetic. The **61.7% reduction** is a comparison of setup estimates under the same scoring rule. Actual shop savings require measured changeover times.

## How it works

### 1. Measure how closely two parts match

The [STEP reader](src/cad.js) converts each surface to triangles. The [geometry code](src/optimizer.js) extracts 21 shape features, surface area and volume. Each part has 34 possible neighbors. Counting each pair once gives **35 × 34 ÷ 2 = 595 comparisons**.

![A carry loop lid and a flip top lid. Shape contributes 57.22 points, size 24.35 and compactness 14.47.](docs/lid-comparison.jpg)

The carry loop and flip top look different from above, but both fit a 90 mm opening. Their mesh measurements produce a **96.04% match**. The algorithm uses the geometry without reading their product names.

- **Shape** counts for 60%. It compares how surface area and surface directions are distributed.
- **Size** counts for 25%. It uses the square root of surface area.
- **Compactness** counts for 15%. It uses volume divided by size cubed.

### 2. Find groups without naming them in advance

The [clustering code](src/groups.js) starts with one group per part. It compares the geometry gap with the difference between the three sorted dimensions of the bounding boxes. Geometry carries twice the weight.

$$
d = \frac{2\times\text{geometry gap}+\text{box gap}}{3}
$$

The two lids have a geometry gap of **3.96%** and a box gap of **0.68%**. Their combined distance is about **2.9%**, the smallest of the 595 pairs. They merge first.

Now consider the angled straw lid. Its distance to the carry loop is 4.67%, and its distance to the flip top is 3.79%. **Average linkage** takes the mean of all cross-group distances. Here that gives **(4.67% + 3.79%) ÷ 2 = 4.23%**. The straw lid joins the pair when this becomes the smallest remaining average.

![The clustering tree compares two through eight groups. Five groups have the highest mean silhouette score, 0.578.](docs/clustering.jpg)

**Why five groups?** For each possible cut, the silhouette score compares how close each part is to its own group and to the nearest other group. Tighter groups with clearer separation score higher. Five groups give the highest average in this batch, **0.578**.

### 3. Choose the manufacturing order

Clustering describes which parts belong together. The [sequence optimizer](src/optimizer.js) uses the pairwise setup estimates directly, so it can search across all parts without locking in the clusters.

For this demo a 0% match costs six minutes of setup, and a perfect match costs zero. For the two lids, a 96.04% match leaves a 3.96% gap.

$$
\text{Setup time} = 6\text{ min} \times (1 - 0.9604) \approx 14\text{ seconds}
$$

The planner tries each part as the starting job. At each step it adds the unused part with the shortest setup time. It then tries reversing sections of each candidate order and the original input. This refinement is called **2-opt**.

| One reversal in the original order | Jobs in positions 04–08 | Total setup for all 35 jobs |
|---|---|---:|
| Before | 004 → 005 → 006 → 007 → 008 | 56.96 min |
| After | 004 → 007 → 006 → 005 → 008 | 53.57 min |

Because the costs are symmetric, the two internal links have the same cost in reverse. Only the two outer links change. That one move saves **3.39 estimated minutes**. The planner adds up the times of all 34 transitions and keeps the lowest total it finds. This search does not guarantee a global optimum.

![The seven lid designs occupy positions 08 to 14, from the sip rim through the twist grip.](docs/lids.jpg)

## Reproduce the result

Use Node.js 20 or newer from the repository root. The command-line planner and unit tests have no installation step.

```sh
node sequence.js samples/step --out result --copy-step
node sequence.js samples/step --rounds 6 --batches 3 --out three-batches --copy-step
node scripts/evaluate.js
node --test tests/*.test.js
```

The first command creates `result/sequence.csv`, `result/plan.json` and a numbered `result/ordered/` folder. The second exports the 105-job example. To run your own batch, replace `samples/step` with a folder of STEP or STP files, or use **Import parts** in the browser. To plan several different inputs, [supply each additional folder with `--next`](GUIDE.md#search-rounds-and-consecutive-batches).

For a real machine, add measured material, fixture and tool-change costs and validate the proposed order with the shop. The model covers one machine and omits cutting times, deadlines and precedence constraints.

[Import formats and demo guide](GUIDE.md) · [Equations and benchmark over 30 shuffles](ALGORITHM.md) · [Rebuild the animation](GUIDE.md#rebuild-the-film) · [Third-party credits](GUIDE.md#files-and-credits)
