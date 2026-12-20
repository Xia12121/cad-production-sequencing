# How to sequence CAD models for one machine

The planner orders jobs on one machine. Each part appears once per batch. The objective is to minimize the sum of estimated changeover times across adjacent jobs. One batch of 80 parts has 79 transitions. Each additional batch adds one transition from the previous batch plus its own internal transitions. There is no initial setup or return to the first job.

## Worked example from the film

**How do 80 files become 3,160 comparisons?** Each part has 79 possible partners. Switching A to B has the same score as switching B to A, so the planner needs only `80 × 79 ÷ 2 = 3,160` distinct comparisons.

**Why put the flip top next to the carry loop?** The two STEP meshes share similar dimensions and surface distributions despite their different top features. Their common 90 mm socket is visible in the film. The algorithm uses the measured surfaces directly. Multiply each match by its weight to get points out of 100.

| Measured feature | Match for P-004 and P-007 | Weight | Points |
|---|---:|---:|---:|
| Shape from 21 surface features | 95.37% | 60% | 57.22 |
| Size from the square root of area | 97.42% | 25% | 24.35 |
| Compactness from volume divided by size cubed | 96.44% | 15% | 14.47 |

Adding `57.22 + 24.35 + 14.47` gives **96.04 points out of 100**. All examples round for display. The planner uses the full precision of each feature.

**What does that mean for setup?** In this demo, a perfect match takes zero setup time and a 0% match takes six minutes. A 96.04% match leaves a 3.96% gap. Multiplying six minutes by that gap gives about 0.24 minutes, or **14 seconds**. Of the 79 possible next parts after P-004, P-007 scores the lowest under this assumption. A production deployment would need measured times to calibrate the model.

**How do three lids form a cluster?** For shape similarity `S` between 0 and 1, take the geometry difference `1 − S`. To estimate the relative difference in bounding boxes, sort each part’s three lengths, compare corresponding lengths with `|x − y| / max(x,y)` and average the three results. Call that average `B`.

Two sides of both bounding boxes measure 94 mm. The two heights differ by `(54.10 − 52.99) ÷ 54.10 ≈ 2.05%`. The mean box gap is `(0% + 0% + 2.05%) ÷ 3 ≈ 0.68%`. Give the geometry gap twice the weight of this box gap.

The clustering distance is `d = [2 × (1 − S) + B] / 3`. For the carry loop and flip top, this gives `(2 × 0.03955 + 0.00683) / 3 ≈ 0.02864`. The film rounds this distance to 2.9%. This pair merges at step 7 of the 79 merges.

The angled straw lid is 0.04670 from the carry loop and 0.03790 from the flip top. Its average distance to the new cluster is `(0.04670 + 0.03790) / 2 = 0.04230`. Other pairs in the batch merge in between. At the 17th merge this is the smallest average, so the three lids become one cluster. In general, average linkage compares the mean of *every* cross-group pair.

**Why five groups?** For part i, let a be its mean distance to other members of its own group. Let b be its smallest mean distance to another group. Its silhouette is `(b − a) / max(a,b)`. A singleton scores zero. A higher score indicates a better fit.

At the five-group cut, P-004 has a mean distance of 9.74% to the 15 other lids. Its nearest other group is the 16 phone stands, at 19.53% on average. The lid scores `(19.53% − 9.74%) ÷ 19.53% ≈ 0.501`. Repeat this for each part. Average all 80 scores to evaluate the cut. The five-group average is **0.635**.

| Groups | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mean silhouette | 0.378 | 0.483 | 0.597 | **0.635** | 0.612 | 0.555 | 0.478 |

Run `node scripts/film/group_trace.cjs --eighty` to see every merge and silhouette score. [The clusterer](src/groups.js) uses only geometric cues. The browser checks that the recovered memberships match the reference labels, then uses those names for display and a fixed family order for the two rounds. This sample recovers all five families without using the labeled fallback. The CLI accepts one representative job ID per group to prescribe the same group order without supplying labels.

### How the second round works

The first round fixes the membership and order of the five families while preserving the file order inside each one. Each family contributes 15 internal transitions. Four more transitions connect the last part of a family to the first of the following family.

For each family of 16, [the optimizer](src/optimizer.js) tries each starting job. It repeatedly appends the nearest unused design. For the cup lids, the film shows three examples. Starting from P-004 yields 8.01 estimated minutes. P-054 yields 7.80, and P-078 yields 7.63. Each estimate includes all 16 lids. Each greedy path and the file order then undergo a 2-opt search. At each step the search reverses the section that saves the most time until no tested reversal improves the score or the iteration limit is reached.

**Why can a reversal save time?** Assume the setup cost is symmetric. In the five-lid example, reversing the middle three jobs changes the two links at the ends. Each link inside the reversed section keeps its cost.

| Order | Last five lids in this example | Setup for 16 lids |
|---|---|---:|
| File order | 066 → 074 → 075 → 077 → 078 | 10.46 min |
| One illustrative 2-opt move | 066 → 077 → 075 → 074 → 078 | 10.01 min |

The boundary costs fall from `0.3935 + 1.1451` to `0.3216 + 0.7672` minutes. This example selects a three-job reversal for clarity. The actual search considers all lengths. Its winning route takes **6.97 estimated minutes** for the 16 lids.

**How are the families joined?** [The second pass](src/family-refine.js) keeps the best internal order and the file order for each family, considers both directions and drops any internally worse option. For a possible order $r$ in family $k$, let $W(r)$ be its internal time and $D_k(r)$ the best cumulative time through that family ending with this order. Start with $D_1(r)=W(r)$.

$$
D_k(r)=W(r)+\min_{q\in R_{k-1}}\left[D_{k-1}(q)+t(\mathrm{last}(q),\mathrm{first}(r))\right]
$$

The transition $t$ is evaluated once per join in a complete schedule. Keep the cheapest prefix ending at each last job, then trace back from the cheapest final choice. For a family of at most eight jobs, the code can enumerate all permutations and retain the cheapest path per ordered pair of endpoints. Larger families use the heuristic above. Dynamic programming is exact over the retained candidates. It does not certify a globally optimal route over all permutations.

| Component | Grouped | Refined | Estimated saving |
|---|---:|---:|---:|
| 75 within-family transitions | 47.65 min | 29.16 min | 18.50 min |
| 4 transitions across families | 7.36 min | 6.40 min | 0.96 min |
| 79 total | 55.02 min | 35.56 min | 19.46 min |

All totals and differences use unrounded costs. Holding the family order fixed is a scheduling choice. A family-constrained schedule may cost more than a completely unrestricted search. On this example the unrestricted search gives 35.28 minutes. The within-family demonstration keeps the same five blocks throughout round 2.

Run `node scripts/film/family_trace.cjs` to obtain the actual orders, worked reversal, candidate starts and setup times. The [numbered model export](samples/eighty/Ordered-STEP.zip?raw=true) includes the full plan and per-step costs.

## Search rounds and batch boundaries

The separate 35-part companion planner supports repeated production. A **search round** tests another way to order the same jobs. A **production batch** adds jobs to the machine queue. In [Plan batches](GUIDE.md#plan-batches), six rounds on three identical batches of 35 designs produce **105 jobs**. The planner computes the search once and reuses it across the three batches.

### What changes in each round?

[The search](src/optimizer.js) records the best complete order found through each round. Round 0 saves the input as a fallback. A round can test many routes. The table shows the winning score at each stage for the 35 STEP files with the default geometry weights.

| Round | Orders tested | Best setup per batch, min |
|---:|---|---:|
| 0 | Original file order | 56.96 |
| 1 | Start at the first file, then repeatedly take the cheapest unused neighbor | 23.92 |
| 2 | Try every starting job in this 35-part sample | 23.13 |
| 3 | Find the segment reversal that saves the most time on each candidate, including the input | 22.73 |
| 4 | Try a second reversal on each route | 22.45 |
| 5 | Finish the standard 2-opt search on all candidates | 21.81 |
| 6 | Test moving one job to a different position | 21.81 |

Round 6 tries moving one job. Each subsequent round increases the block length by one, reaching seven consecutive jobs at round 12. For each candidate, the search tests other insertion positions in both directions, takes the best improving move and applies 2-opt again if the move succeeds. This is a form of Or-opt.

The STEP example plateaus at round 5. A zero saving means the tested moves found no better score. In a separate [five-job test](tests/rounds.test.js), moving two jobs together in round 7 reduces the round 5 estimate from 7.25 to 7.08 minutes.

### Why can reversing a batch save time?

The best forward order starts with P-005 and ends with P-019. Repeating it creates a P-019 → P-005 change worth 1.8485 minutes at each join. Reversing the middle batch preserves all its internal costs because switching in either direction has the same score. The first join becomes P-019 → P-019 and the second becomes P-005 → P-005. Both jobs at each join still run. The model assumes the setup can stay in place.

The [sequence for three batches](samples/three-batches.csv) contains `3 × 34 = 102` internal transitions plus two joins. The same 105 jobs appear in all three comparisons.

| Plan | Within batches, min | At joins, min | Total, min | Estimated cost at USD 90/h | Family changes |
|---|---:|---:|---:|---:|---:|
| File order | 170.89 | 2.17 | 173.05 | USD 259.58 | 75 |
| Repeat forward | 65.44 | 3.70 | 69.14 | USD 103.70 | 14 |
| Connected plan, forward → reverse → forward | 65.44 | 0.00 | 65.44 | USD 98.16 | 12 |

Connecting the batches saves another **3.70 estimated minutes** beyond refining each batch separately. Totals use unrounded scores. This assumes continuous work on the same machine with no mandatory reset between batches. Loading, cutting, cleaning and any required restart time are outside the model.

### How does the planner connect different batches?

Batch order is fixed. Jobs stay in their own batches. A route with a slightly higher internal cost can win if its endpoints make the joins cheaper. For example, suppose a middle batch starts after a cube of side 1 and must finish before a cube of side 2. In the [dimension-only test](tests/runs.test.js), switching between cubes of sides `x` and `y` costs `6 × |x − y| / max(x, y)` minutes. The middle order 1 → 2 → 3 costs 5 internally and 2 to return to side 2. Keeping the input order 1 → 3 → 2 costs 6 internally and zero at both joins. That earlier candidate saves a minute overall.

[The batch planner](src/runs.js) solves this choice by dynamic programming. For each batch $b$, let $R_b$ contain every order recorded from round 0 through the requested round, in both directions. Let $W(r)$ be the internal setup time of route $r$, and $t(i,j)$ the [transition time](#scoring-a-transition) between two jobs. Define $C_b(r)$ as the lowest total from batch $b$ to the end when batch $b$ uses route $r$.

The final batch $B$ has no outgoing join, so $C_B(r)=W(r)$. Work backwards one batch at a time.

$$
C_b(r)=W(r)+\min_{s\in R_{b+1}}\left[t\bigl(\mathrm{last}(r),\mathrm{first}(s)\bigr)+C_{b+1}(s)\right]
$$

For each route, save the next route that minimizes the join plus all remaining work. Pick the cheapest first route and follow these choices forward. Every join is charged exactly once.

This finds the lowest score **among the retained routes**. The candidate pool includes the input and every previous round, so adding rounds cannot make the connected score worse. The search within a batch is still heuristic. For $B$ batches and at most $K=2(R+1)$ routes per batch after $R$ rounds, connecting them requires at most $(B-1)K^2$ join evaluations and $O(BK)$ stored choices.

The tests compare this recurrence with exhaustive enumeration of all retained routes for a small mixed example. They also check the round history, all 105 job occurrences, boundary charges, output files and input limits.

```sh
node --test tests/rounds.test.js tests/runs.test.js tests/runs-cli.test.js
```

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

The planner caches all pair costs and keeps the input order as a candidate. In the unrestricted 35-part benchmark, it builds 35 greedy routes, starting once from each job and repeatedly appending the closest unused job. It refines each route and the input with 2-opt, repeatedly reversing the segment with the largest improvement. Either endpoint can move. Ties favor earlier input indices. The heuristic has no guarantee of global optimality.

For a mesh of `T` triangles, signature extraction takes `O(T)` time and temporary space. For `n` jobs with bounded tool lists, the matrix takes `O(n²)` time and space. Each greedy start, 2-opt pass or fixed-length block search takes `O(n²)` time. The standard search through round 5 uses at most `2n` passes per candidate and limits the number of starts above 80 jobs. Successful block moves in later rounds can trigger additional 2-opt passes.

**For production use**, validate the scoring weights against measured changeovers and review tooling, fixture compatibility, material, tolerances and machine constraints. Different parts can share a signature. Missing process data can understate setup effort. The model omits directional changeovers, processing durations, due dates, precedence and multiple machines. It produces a proposed order for review.
