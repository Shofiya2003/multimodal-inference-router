# Setup and Reproduction

How the experiments were set up, how to rerun them on AWS, and where the code and results live.

## 1. Environment

Every node serves **Qwen2.5-Omni-3B** in llama.cpp's `llama-server` (commit `8642541b2`) on CPU, in AWS `us-west-2`, Ubuntu 24.04. Requests are temperature 0, at most 128 output tokens, and no prompt cache, so the same input gives the same answer on every node.

The synthetic workload has four request types in nine sizes: chat (Dolly-15k), text summarization of 512/1,024/3,072 tokens (CNN/DailyMail), image description of 1/2/4 images (COCO 2017), and audio transcription of 10/40 s (Mini LibriSpeech). The macrobenchmark adds real CoQA, ShareGPT, VisDial and Audio Dialogues conversations.

```bash
git clone https://github.com/Shofiya2003/multimodal-inference-router.git && cd multimodal-inference-router
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./src/run.sh qwen                    # builds llama.cpp, downloads Q8_0 + mmproj, starts llama-server
python src/loaders/dolly.py --download && python src/loaders/cnn_dailymail.py --download \
  && python src/loaders/coco.py --download && python src/loaders/librispeech.py --download
```

## 2. Tests

```bash
PYTHONPATH=src python -m pytest tests
```

## 3. Node profiles

The router's cost model uses per-node, per-workload profiles. On each node, with nothing else running:

```bash
python src/benchmark.py --node <node>-p2 --repeats 2 --concurrency 1 --output natural
python src/benchmark.py --node <node>-p2 --repeats 2 --concurrency 1 2 --output fixed
```

Profiles are in [`results/phase1/`](../results/phase1/); interference matrices are in [`results/interference/`](../results/interference/); concurrency sweeps in [`results/concurrency/`](../results/concurrency/).

## 4. Seven-policy evaluation

The routing cluster uses `c7a.2xlarge` (AMD Genoa, 2 slots), `c7i.2xlarge` (Sapphire Rapids with AMX, 2 slots) and `m8g.xlarge` (Graviton4, 2 slots). Start `llama-server` on each node with `CACHE_RAM=0 SLOTS=2 CTX=8192 ./src/run.sh qwen Q8_0` and expose ports 18080–18082 through SSH tunnels.

On the router, with the virtual environment active:

```bash
NODES=results/routing-split/nodes.aws-amx.json
EXP=results/7-policies
mkdir -p results/reproduction/logs

set -euo pipefail
for load in 0.6 1.0 1.4; do
    for policy in least ect stage stage-split stage-tpot stage-prefix stage-both; do
        python -u src/main.py run \
            --nodes "$NODES" \
            --trace "$EXP/traces/mixed-load${load}-s1.csv" \
            --policy "$policy" --cluster reproduction \
            --seed 1 --output natural \
            --reuse-profile "$EXP/profiling/pilot.csv" \
            2>&1 | tee "results/reproduction/logs/${load}-${policy}.log"
    done
done
```

Run policies sequentially on an otherwise idle cluster. The same traces and SLO targets are used for every policy; measured latencies vary between runs.

## 5. Repository layout

- [`src/`](../src/README.md): benchmark client, routing policies (`router/`), stage simulator, trace generator, cluster runner, macrobenchmark pipeline, server setup.
- [`tests/`](../tests/): unit tests for the adaptive, stage-aware, prefix-reuse and macrobenchmark code.
- [`analysis/`](../analysis/): figures and the scripts that regenerate them — `figures/`, `quantization/`, `routing/`.
- [`results/`](../results/): `phase1/` node profiles, `interference/`, `concurrency/`, `quality/`, `split/` KV migration, `routing/` (Phase 1 routing), `routing-stage/` (live `stage`), `routing-split/` (`stage-split`), `tpot-prefix/` (TPOT/prefix MVP simulation), `7-policies/` (final seven-policy evaluation, with interactive [`router_report.html`](../results/7-policies/report/router_report.html)), `macro-team-mixed/` (team macrobenchmark and analysis tables).
- [`data/reuse/`](../data/reuse/): multi-turn dialogue manifests and media for prefix reuse.
- [`traces/`](../traces/): `phase2/` Poisson and on/off traces, `macro/` Azure-trace conversation workloads.
- [`docs/`](.): experiment write-ups and background.
- [`patches/`](../patches/): llama.cpp patch that reports per-request encoding time.

## 6. Results format

`summary*.csv` has one row per run and group (all requests, each request type, each node) with median and p95 end-to-end latency, TTFT, queue time, throughput, cost per 1,000 requests and SLO attainment. `requests*.csv` has one row per request. New replay results are appended to `results/routing/`; filter by `cluster` and `run_id` to separate runs.
