= Evaluation <sec-evaluation>

After end-to-end results, we add STRIDE's mechanisms in the order of @sec-router-design, keeping each only if it measurably helps.

== Methodology <sec-eval-method>

*Workloads.* The _synthetic benchmark_ replays @tab-traces. The _macrobenchmark_ replays real requests (VQAv2/COCO images, CoQA, ShareGPT, 15 three-turn conversations) on Azure LLM Inference 2023 arrivals at loads 1.0 and 1.4 (M1.0, M1.4). P100-s1, P100-s2, B70-s1, M1.0 and M1.4 are the _demanding workloads_.

*Policies.* RR and Least are load-based; ECT is our Phase 1 completion-time router, and Adaptive adds per-modality-pair slowdowns to it. *STRIDE*, our final router, is Stage-Split (@tab-policy-config); Stage is STRIDE without splitting. Each ablation run removes one component on P100-s1 and B70-s1.

*Statistics.* Most configurations ran once (#super[†]: mean of two runs). Repeats differ by 7–9 points, so we treat the five demanding workloads as replicates and report mean gaps with 95% t-intervals.

== End-to-end results <sec-eval-main>

#figure(
  table(
    columns: (1.3fr, 0.7fr, 0.8fr, 0.8fr, 0.75fr, 0.7fr, 0.7fr), align: (left, right, right, right, right, right, right),
    stroke: none, inset: (x: 3pt, y: 2.5pt),
    table.hline(stroke: 0.75pt),
    table.header([Policy], [P60-s1], [P100-s1], [P100-s2], [B70-s1], [M1.0], [M1.4]),
    table.hline(stroke: 0.4pt),
    [RR], [58.0], [38.8], [26.3], [28.6], [–], [–],
    [Least], [73.2], [37.6], [20.1], [31.0], [–], [–],
    [Adaptive], [84.8], [33.7], [23.5], [23.8], [–], [–],
    [ECT], [*85.7*], [53.9], [38.5], [34.1], [46.4], [9.2],
    [Stage], [*85.7*], [56.7#super[†]], [*46.9*], [39.7], [55.2], [13.6],
    [STRIDE], [84.8], [*59.6*#super[†]], [41.9#super[†]], [*46.0*], [*61.3*], [15.1],
    [Stage-TPOT], [–], [–], [–], [–], [56.2], [*17.3*],
    [Stage-Prefix], [–], [–], [–], [–], [55.2], [13.2],
    [Stage-Both], [–], [–], [–], [–], [54.1], [11.4],
    table.hline(stroke: 0.75pt),
  ),
  placement: top, scope: "parent",
  caption: [Requests meeting all SLOs (%); higher is better. #super[†] Mean of two runs.],
) <tab-eval-main>

#figure(
  text(size: 8.5pt, table(
    columns: (0.6fr, 1.15fr, 1.15fr, 1.15fr), align: (left, right, right, right),
    stroke: none, inset: (x: 2pt, y: 2.5pt),
    table.hline(stroke: 0.75pt),
    table.header([SLO met], [ECT→Stage], [Stage→STRIDE], [ECT→STRIDE]),
    table.hline(stroke: 0.4pt),
    [All], [*+6.0* (2.8, 9.2)], [+2.4 (−3.4, 8.1)], [*+8.4* (2.4, 14.3)],
    [TTFT], [*+2.9* (0.4, 5.4)], [−2.3 (−8.8, 4.3)], [+0.6 (−6.0, 7.2)],
    [TPOT], [+2.6 (−2.1, 7.4)], [*+8.3* (5.2, 11.5)], [*+11.0* (6.0, 15.9)],
    [E2E], [*+6.1* (0.4, 11.9)], [+1.4 (−2.2, 5.0)], [*+7.5* (2.6, 12.4)],
    table.hline(stroke: 0.75pt),
  )), caption: [Gain from each step, mean over the five demanding workloads (points, 95% CI). Bold: interval excludes zero.],
) <tab-eval-gaps>

Under load, STRIDE beats ECT on all five demanding workloads, by 8.4 points on average (@tab-eval-gaps), and RR, Least and Adaptive by 15–26 points on every synthetic one (@tab-eval-main).

*Tail, throughput and cost.* On the demanding synthetic traces, p95 E2E is 823–870 s for RR, 81–357 s for Least and 68–175 s for ECT, Stage and STRIDE, with no consistent leader among the last three (@fig-eval-cdf). On P100-s2 STRIDE completes 0.179 req/s vs. 0.168 for ECT and 0.149 for Least. At \$0.947/hr, all policies cost \$2.15–2.17 per 1,000 completed requests on P60-s1, but per 1,000 requests meeting all SLOs on M1.0 STRIDE costs \$2.02 vs. \$2.69 for ECT (25% less).

#figure(
  image("figures/eval_cdf.svg", width: 80%),
  placement: top, scope: "parent",
  caption: [Latency CDFs on P100-s1; curves further left are better.],
) <fig-eval-cdf>

== Step 1: holding and stage-aware scheduling <sec-eval-gains>

#figure(
  table(
    columns: (2.2fr, 0.8fr, 0.8fr), align: (left, right, right),
    stroke: none, inset: (x: 3pt, y: 2.5pt),
    table.hline(stroke: 0.75pt),
    table.header([STRIDE run], [P100-s1], [B70-s1]),
    table.hline(stroke: 0.4pt),
    [Full policy], [59.6#super[†]], [46.0],
    [No holding], [28.7], [26.2],
    [No peer delay ($lambda = 0$)], [65.2], [39.7],
    [No online correction], [69.7], [45.2],
    [No interference model], [66.9], [45.2],
    table.hline(stroke: 0.75pt),
  ), caption: [Ablation of STRIDE: met all SLOs (%).],
) <tab-eval-ablation>

Stage adds 6.0 points over ECT, via TTFT (+2.9) and deadlines (+6.1), and @tab-eval-ablation traces this to holding. Removing holding costs 28 points (95% CI −35 to −22, paired by request), dropping STRIDE below ECT (28.7% vs. 53.9% on P100-s1); removing peer delay, online correction or the interference model costs no more than run-to-run variation.

We attribute this to fast-node load. Under load the c7a, the fastest prefill node, is idle only 4–11% of the time, so an immediately dispatched request often lands beside a long prompt that stalls it (Finding 2); holding avoids this. On P60-s1 the c7a is idle 38–41% of the time, so a fast slot is usually free and the informed policies tie. We therefore keep holding as STRIDE's core mechanism; no finer prediction term is individually necessary.

== Step 2: EP+D splitting <sec-eval-split>

Splitting raises TPOT attainment by 8.3 points on all five demanding workloads, with no established change in TTFT or deadlines (@tab-eval-gaps); on P100-s1, p90 TPOT falls from 299 to 226 ms (@fig-eval-cdf). Images gain most: on M1.0 they meet all SLOs 70% of the time vs. 57% under Stage and 48% under ECT.

We attribute this to Findings 1 and 3: splitting moves media and long-text decodes to the m8g, the fastest decoder, away from later prompt work, and the copy is cheap (median 38 MB in 0.80 s, 2.8% of TTFT; all 815 restores succeeded). The costs: p95 TTFT on P100-s1 rises from 40.0 to 60.9 s, and 33% of copies are wasted because the request still decodes on its source. We therefore split media and long-text requests when streaming SLOs matter and prefer Stage when first-token latency matters most.

== Step 3: TPOT protection and prefix reuse <sec-eval-ext>

Neither extension moves attainment beyond run-to-run variation. In paired Poisson runs, Stage-TPOT gains 1.8–3.6 points over Stage up to 120% load and loses 2.7 at 140%; its penalty is disabled under backlog ($I_q = 0$), the common case under load. Prefix reuse cuts TTFT by 95.9% in isolation (Finding 4), yet Stage-Prefix and Stage-Both match Stage: 23–33% of follow-ups arrive while their slot is busy, and the median follow-up reuses only 14 cached tokens. We therefore leave both off by default.

== Overheads <sec-eval-overheads>

KV copies total 2.2–4.2 GB per 15-minute run (59–122$times$ the request payload, under 5 MB/s). STRIDE's median routing decision takes 0.4–2.2 ms (10 ms at M1.4) vs. 40–56 µs for ECT, under 0.1% of median TTFT. We did not score output quality: even greedy decoding changes output length for 12% of requests on the same node, so we cannot show that routing preserves outputs exactly.

== When routing helps <sec-eval-summary>

Overall, routing helps only when the fast nodes are busy. At light load a simple policy suffices: ECT matches STRIDE. Under load, two mechanisms give STRIDE its 8.4-point lead over ECT at 25% lower cost per request meeting its SLOs: holding protects first tokens and deadlines, and splitting protects streaming. Finer prediction, TPOT protection and prefix reuse add nothing measurable, so STRIDE can likely be reduced to holding plus selective splitting. Under overload (M1.4) no policy meets all SLOs for more than 17% of requests; that regime needs admission control, not routing.
