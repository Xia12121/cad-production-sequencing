# How to sequence CAD models for one machine

The planner orders a batch for one machine. Each part appears once. The objective is to minimize the sum of estimated changeover times across adjacent jobs. The 35-part demo has 34 transitions, with no initial setup or return to the first job.

## Worked example from the film

**How do 35 files become 595 comparisons?** Each part has 34 possible partners. Switching A to B has the same score as switching B to A, so the planner needs only `35 × 34 ÷ 2 = 595` distinct comparisons.

**Why put the flip top next to the carry loop?** The two STEP meshes share similar dimensions and surface distributions despite their different top features. Their common 90 mm socket is visible in the film. The algorithm uses the measured surfaces directly. Multiply each match by its weight to get points out of 100.

| Measured feature | Match for P-004 and P-007 | Weight | Points |
|---|---:|---:|---:|
| Shape from 21 surface features | 95.37% | 60% | 57.22 |
| Size from the square root of area | 97.42% | 25% | 24.35 |
| Compactness from volume divided by size cubed | 96.44% | 15% | 14.47 |

Adding `57.22 + 24.35 + 14.47` gives **96.04 points out of 100**. All examples round for display. The planner uses the full precision of each feature.

**What does that mean for setup?** In this demo, a perfect match takes zero setup time and a 0% match takes six minutes. A 96.04% match leaves a 3.96% gap. Multiplying six minutes by that gap gives about 0.24 minutes, or **14 seconds**. Of the 34 possible next parts after P-004, P-007 scores the lowest under this assumption. A production deployment would need measured times to calibrate the model.

**How do three lids form a cluster?** For shape similarity `S` between 0 and 1, take the geometry difference `1 − S`. To estimate the relative difference in bounding boxes, sort each part’s three lengths, compare corresponding lengths with `|x − y| / max(x,y)` and average the three results. Call that average `B`.

Two sides of both bounding boxes measure 94 mm. The two heights differ by `(54.10 − 52.99) ÷ 54.10 ≈ 2.05%`. The mean box gap is `(0% + 0% + 2.05%) ÷ 3 ≈ 0.68%`. Give the geometry gap twice the weight of this box gap.

The clustering distance is `d = [2 × (1 − S) + B] / 3`. For the carry loop and flip top, this gives `(2 × 0.03955 + 0.00683) / 3 ≈ 0.02864`. This value, shown as 2.9% in the film, is the smallest of all 595 distances, so those two pieces merge first.

The angled straw lid is 0.04670 from the carry loop and 0.03790 from the flip top. Its average distance to the new cluster is `(0.04670 + 0.03790) / 2 = 0.04230`. Other pairs in the batch merge in between. At the fourth merge this is the smallest average, so the three lids become one cluster. In general, average linkage compares the mean of *every* cross-group pair.

**Why five groups?** For part i, let a be its mean distance to other members of its own group. Let b be its smallest mean distance to another group. Its silhouette is `(b − a) / max(a,b)`. A singleton scores zero. A higher score indicates a better fit.

At the five-group cut, P-004 has a mean distance of 10.79% to the six other lids. Its nearest other group is the seven phone stands, at 19.30% on average. The lid scores `(19.30% − 10.79%) ÷ 19.30% ≈ 0.441`. Repeat this for each part. Average all 35 scores to evaluate the cut. The five-group average is **0.578**.

| Groups | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mean silhouette | 0.356 | 0.460 | 0.567 | **0.578** | 0.551 | 0.500 | 0.452 |

Run `node scripts/film/group_trace.cjs` to inspect all 34 merges and the individual silhouette scores. The default sequencing objective uses the geometric transition score directly, independently of these clusters.

**Why refine the order?** The locally cheapest next job can make later transitions expensive. The planner tries each of the 35 starting jobs, then refines those greedy candidates and the original order. The film illustrates the first reversal on the original input.

| Order | Jobs in positions 04–08 | Full sequence estimate |
|---|---|---:|
| Input | 004 → 005 → 006 → 007 → 008 | 56.96 min |
| After one reversal | 004 → 007 → 006 → 005 → 008 | 53.57 min |

The internal links run in reverse at the same cost because the distance is symmetric. Only the two links to the outside jobs change. Their combined score falls from 4.3267 to 0.9346 minutes. This first move saves 3.39 illustrative minutes.

**How is the final order selected?** Each refined candidate is scored across 34 transitions. The winning candidate started its greedy search at P-019 and improved from 23.46 to 21.81 illustrative minutes. The implementation displays the equivalent reverse direction starting at P-005, which has the same total. The numbered export contains `010_P-004.step` followed by `011_P-007.step`. Family labels are applied for display after sequencing. This is the best order found by the heuristic.

Run `node scripts/film/trace.cjs` to print the matrix, features, starting sequences and reversal history for this example.

## Synthetic benchmark

The 35 synthetic STEP designs include seven variants each of bottles, cup lids, desk trays, drawer pulls and phone stands. Variants differ in shape and construction. The desk trays, for example, include six rounded compartments, parallel pen channels and a curved divider.

The benchmark recomputes geometry from cached STEP triangles. Each job carries an anonymous ID, bounding-box dimensions, surface area, volume and a shape signature. The evaluator keeps family labels separate and counts adjacent pairs from different families after sequencing.

| Bundled order | Setup score in illustrative minutes ↓ | Mean adjacent similarity ↑ | Family changes ↓ |
|---|---:|---:|---:|
| Input | 56.96 | 72.08% | 25 |
| Groups only, file order within each | 26.95 | 86.79% | 4 |
| Nearest neighbor from the first job | 23.92 | 88.28% | 5 |
| Multi-start search with 2-opt | 21.81 | 89.31% | 4 |

The groups-only baseline orders clusters by their first appearance in the input and retains input order within each cluster. It yields four family changes. The search also yields four, but trims another 5.14 illustrative minutes by selecting lower-cost neighbors.

The optimized order groups each family into one uninterrupted run, reaching the minimum of four family changes. The geometric setup score fell by 61.7% from the input order. In this experiment the score equals `34 × 6 × (1 − mean similarity)` with similarity expressed as a fraction. The reduction measures geometric differences only. Actual factory savings remain unknown.

We repeated the comparison on 30 Fisher–Yates permutations of the same parts using xorshift32 seeds 1 through 30. Each cell gives the mean and observed range.

| Order | Setup score in illustrative minutes | Family changes |
|---|---:|---:|
| Input | 58.21 [50.21, 63.06] | 27.70 [21, 30] |
| Groups only | 29.57 [27.77, 31.30] | 4.00 [4, 4] |
| Nearest neighbor | 24.23 [23.13, 25.56] | 4.80 [4, 5] |
| Multi-start search with 2-opt | 21.81 [21.81, 21.81] | 4.00 [4, 4] |

The multi-start search scored below the greedy baseline and achieved four family changes on all 30 permutations. This measures sensitivity to input order on one synthetic batch. Performance on new product families remains untested.

Run from the project root with Node.js. The benchmark reads only the bundled samples and writes results to the terminal.

```sh
node scripts/evaluate.js
node --test tests/optimizer.test.js tests/shape.test.js
```

## Scoring a transition

[The planner](src/optimizer.js) uses a symmetric cost. The default weights are adjustable estimates in minutes.

| Component | Default contribution |
|---|---|
| Geometry | 6 × geometric distance |
| Material | 10 for a change |
| Fixture | 8 for a change |
| Tools | 5 × (1 − shared tools / distinct tools across both jobs) |

Unknown fields contribute zero. An empty tool list means unknown. The default hourly rate of USD 90 converts estimated minutes to cost and has no effect on the order.

**Mesh comparison.** For each mesh, compute a 21-number signature from surface area fractions. The first four numbers describe the spread of centered positions and face normals. Each second-moment matrix is scaled to trace one. The two features per matrix are three times the sum of pairwise eigenvalue products and 27 times the determinant.

The remaining 17 values form a histogram of distances from the surface centroid to triangle planes, weighted by triangle area. Distances are divided by the root-mean-square surface radius, clipped at two and interpolated between neighboring bins. Translation, rotation and uniform scaling preserve this signature up to numerical precision.

Signature distance combines the mean absolute difference of the four moments (50%), histogram total variation (25%) and normalized one-dimensional earth mover’s distance (25%). The latter measures how far area must move between bins to match the other histogram.

Geometric distance is a weighted mean of the available comparisons. Numeric differences use `abs(a − b) / max(a, b)` with zero for equal values. Pair similarity is one minus geometric distance.

| Available inputs | Comparisons and relative weights |
|---|---|
| Two mesh signatures | Signature distance 60, `√area` 25, `volume / area^1.5` 15 |
| Either signature unavailable | Mean difference of sorted box dimensions 35, volume fraction of box 15, surface area relative to box 10 |
| Optional for either case | Family mismatch 30, hole count difference 10 |

## Display groups for unlabeled models

When no family labels are provided, [the browser](src/groups.js) builds a separate average-linkage hierarchy. The distance is two parts geometric distance and one part mean relative difference of the sorted bounding-box lengths. This gives extra weight to the approximate size of the required stock. Arbitrary rotations can change those bounding-box lengths. The planner itself continues to use the rotation-invariant mesh features above.

The browser considers at most eight groups and skips cuts whose closest pair of groups has average distance at or below 0.10. It chooses the cut with the highest mean silhouette score, using zero for singleton groups and one group as the fallback. The STEP demo computes clusters without labels. All five inferred clusters match the reference families on this batch. Their names are used for presentation after the membership check. Robustness to other design collections remains untested.

## Search and limits

The planner caches all pair costs and keeps the input order as a candidate. In the demo, it builds 35 greedy routes, starting once from each job and repeatedly appending the closest unused job. It refines each route and the input with 2-opt, repeatedly reversing the segment with the largest improvement. Either endpoint can move. Ties favor earlier input indices. The heuristic has no guarantee of global optimality.

For a mesh of `T` triangles, signature extraction takes `O(T)` time and temporary space. For `n` jobs with bounded tool lists, the matrix takes `O(n²)` time and space. Each greedy start and each 2-opt pass take `O(n²)` time. The search uses at most `2n` passes per candidate and limits the number of starts above 80 jobs.

**For production use**, validate the scoring weights against measured changeovers and review tooling, fixture compatibility, material, tolerances and machine constraints. Different parts can share a signature. Missing process data can understate setup effort. The model omits directional changeovers, processing durations, due dates, precedence and multiple machines. It produces a proposed order for review.
