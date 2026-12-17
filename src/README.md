# Code

All code is in `src/`, with the dataset loaders in `src/loaders/`. Run everything from the repository root: results, traces and downloaded data are read and written relative to it.

```
src/
  benchmark.py      Phase 1 single-node benchmark: sends the 9 workloads to one llama-server and records
                    latency, prefill/decode speed, CPU and memory; its request_once() is shared by
                    every tool and also returns encoding_ms (patched llama-server) and response_bytes
  quality.py        answer quality per quantization (ROUGE-L vs f16, word error rate)
  catalog.py        macrobenchmark workload catalog: download/build/stats of the CoQA, ShareGPT and
                    VQAv2 pools, with their measured class costs (catalog_sources/, loaders/catalog.py)
  profile_reuse.py  prefix reuse profiling: cold/warm request timings and per-slot capability checks
  macro_*.py        macrobenchmark pipeline: config, Azure trace conversion, dialogue manifest and
                    pilot, per-node profiles, replay core/runner, queue (macro_queue.sh), tokens,
                    quality and mixed-workload generations (docs/macrobenchmark.md)
  router/           the routing algorithms (a library, no command line):
    router.py       Router with the policies (random, rr, least, ect, slo) and AdaptiveRouter
                    (`adaptive`: router-side queue + learned pairwise slowdowns), the cost model,
                    and the node models it is built from (Phase 1 profiles + nodes.json)
    stage.py        StageRouter and its variants: `stage`, `stage-split` (EP+D disaggregation),
                    `stage-tpot` (TPOT protection), `stage-prefix`/`stage-both` (resident prefix
                    reuse); per-node timelines of prompt work and decode, prompt work freezes
                    neighbours' decode, may hold a request in the queue
    prefix.py       resident-slot state and verified prefix evidence for live KV-cache reuse
    predictor.py, interference.py, calibrate.py, models.py   the adaptive router's predictor,
                    slowdown tables, online calibration and data types
  stagesim.py       stage-level simulator: `validate` (vs exp. 4 slowdowns), `run` (all policies on
                    a trace, including stage-split)
  main.py           the routing runner: `capacity` (predicted cluster capacity), `run` (replays a
                    trace over the live cluster with one policy, incl. adaptive and every stage
                    variant, with live prefix reuse and split KV transfers), `sim` (simulates every
                    policy); summary metrics are in its evaluation stage (evaluate_run / evaluate_sim)
  tracegen.py       all trace generation: steady, bursty, step, ramp and replayed arrivals, mixes,
                    deadlines (`make`), and the routing benchmarks' traces (`phase1`)
                    (docs/phase2-traffic-generation.md)
  corun.py          co-running streams on one node, run from the router: `pairs` (each workload alone,
                    then every pair, one per slot), `groups` (k streams, fixed or drawn from a mix);
                    `summarize` writes the pairs' slowdown matrix, load_matrix() reads it for a router
                    (docs/phase2-interference.md)
  phase2_measurement.py  main.py's side files: request/response bytes, decision time, encoder time,
                    CPU/RAM samples of the nodes and of the router machine
  movement.py       network: time vs size through the request path (`payload`, with `sink` on the
                    other end) and network byte counters per node (`netdev`)
  split.py          prompt on one node, answer on another: every workload alone on every node and
                    split over every pair, KV saved/copied/restored; `summarize` writes costs.json
                    for the routers (docs/phase2-split.md)
  run.sh            builds llama.cpp with patches/llama-stage-profiling.patch (llama-server reports
                    each request's encoding time), downloads the model, starts llama-server with
                    slot saving to ~/slots (runs on each instance)
  experiment.sh     the full single-node concurrency sweep in one command
  perplexity.sh     perplexity of each quantization
  loaders/          dataset loaders, one per modality; each downloads its data with --download
    dolly.py          chat questions (Dolly-15k)
    cnn_dailymail.py  news articles cut to exact token counts (CNN/DailyMail)
    coco.py           images (COCO 2017 validation)
    librispeech.py    speech clips (Mini LibriSpeech)
    multiturn.py      multi-turn dialogue manifests and media replay (data/reuse/)
    catalog.py        macrobenchmark loaders for the catalog pools (CoQA, ShareGPT, VQAv2)
```

Setup on each machine, from the repository root:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/loaders/dolly.py --download && python src/loaders/cnn_dailymail.py --download \
  && python src/loaders/coco.py --download && python src/loaders/librispeech.py --download   # into dataset/
```

Then, for example:

```bash
./src/run.sh qwen                                           # start llama-server
python src/benchmark.py --node c7i.2xlarge                  # profile one node
python src/tracegen.py make --arrivals onoff --load 0.9 --nodes nodes.json
python src/main.py run --trace traces/phase2/... --nodes nodes.json --policy ect --cluster C
python src/corun.py pairs --node c7a.2xlarge-p2 --url http://127.0.0.1:18080 --ssh node-c7a --runs 02 04 07 --pairs 02+04 04+07
python src/corun.py summarize results/interference/c7a.2xlarge-p2__Qwen2.5-Omni-3B-Q8_0
python src/stagesim.py run --trace traces/phase2/poisson-load1.0-s1.csv   # compare all policies offline
```

Scripts import each other by file name (`from benchmark import ...`, `from loaders.coco import ...`), which works because Python puts the running script's folder (`src/`) on the import path. New code goes directly in `src/`.

Don't name a module after a library or standard-library module (for example `datasets.py`, `io.py`, `queue.py`, `random.py`): a file in `src/` would hide the real one for every script.
