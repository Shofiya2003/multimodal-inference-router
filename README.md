# STRIDE: Stage-aware Routing and Interference-aware Disaggregation at the Edge

A routing system for multimodal LLM inference (**Qwen2.5-Omni-3B** on llama.cpp) across heterogeneous CPU nodes on AWS. STRIDE models each request's prompt and decode stages, the interference between requests sharing a node, and places work accordingly — routing, holding, splitting prefill/decode across nodes, or reusing resident KV cache.

**Stack:** Python · llama.cpp / `llama-server` · AWS EC2 (Graviton4, AMD Genoa, Intel Sapphire Rapids) · pandas · matplotlib

## Results

Seven policies replay the same multimodal workload (chat, text, image, audio with three-turn conversations) at three nominal loads. Values are **overall SLO attainment** — the share of requests meeting completion, TTFT and TPOT targets.

| Policy | What it adds | 0.6× load | 1.0× load | 1.4× load |
| --- | --- | ---: | ---: | ---: |
| `least` | Least-loaded baseline | 83.0% | 47.8% | 13.4% |
| `ect` | Earliest completion time | 82.1% | 65.7% | 30.4% |
| `stage` | Stage- and interference-aware routing | 88.4% | 73.6% | 30.0% |
| `stage-split` | + EP+D disaggregation over KV transfer | **93.8%** | 74.2% | 40.3% |
| `stage-tpot` | + TPOT protection for decoding neighbours | 89.3% | 74.2% | 40.7% |
| `stage-prefix` | + resident KV prefix reuse | **93.8%** | **74.7%** | **42.7%** |
| `stage-both` | + TPOT protection and prefix reuse | 92.9% | 68.5% | **42.7%** |

**Key findings**

- **Stage awareness pays off under load.** At 100% load `stage` lifts SLO attainment from 65.7% (`ect`) to 73.6%; at 140%, `stage-prefix` reaches **42.7%**, +12.3 points over `ect` and 30.0% over `stage`.
- **Splitting wins bursts.** `stage-split` meets **46.0%** of SLOs on the bursty 70% trace vs 39.7% (`stage`) and 34.1% (`ect`), and raises TPOT attainment from 73.9% to 81.2% at 100% load.
- **No machine is fastest for everything.** Graviton4 wins bandwidth-bound chat; Genoa wins compute-bound text, images and audio. At 90% load, ECT routing cuts p95 latency from **240 s (`rr`) to 67 s** at 19% lower cost per 1,000 requests.
- **Routing cannot replace capacity.** On the team macrobenchmark (Azure LLM Inference 2023 arrivals), `stage-split` leads at 100% load (61.3% vs 46.4% for `ect`); at 140% every policy's backlog grows and `stage-tpot` leads (17.3% vs 9.2%).

![Overall SLO attainment over time on the team macrobenchmark](results/macro-team-mixed/analysis/macro_attainment_over_time.png)

## How It Works

```
Datasets ──▶ Traffic traces ──▶ STRIDE router ──▶ llama-server workers
                                      ▲                    │
                            offline node profiles   runtime feedback
```

1. **Profile once per node.** Each node is profiled alone per workload and concurrency; the router uses these costs to predict prompt (encode + prefill), decode and KV-transfer times.
2. **Predict stage timelines.** Prompt work runs one request at a time and freezes neighbours' decode on that node. The router keeps a predicted prompt/decode timeline for every running request and corrects it live from the first token.
3. **Score every candidate placement.** For each node, free slot, and later start time, it predicts TTFT, finish time and the delay added to neighbours, then picks the option with the fewest SLO violations. If waiting for a better node wins, the request is held in the router queue.
4. **Extend per policy.** `stage-split` also scores `(src, dst)` pairs where prompt and decode run on different nodes, moving the KV cache; `stage-tpot` penalizes pushing a decoding neighbour over its TPOT budget; `stage-prefix` reuses verified resident KV cache for follow-up turns.

## Repository

| Path | Contents |
| --- | --- |
| `src/` | Router policies (`router/`), stage simulator (`stagesim.py`), runner (`main.py`), trace generator, benchmark client, catalog and macrobenchmark pipeline, server setup |
| `tests/` | Unit tests for the adaptive, stage-aware, prefix-reuse and macrobenchmark code |
| `analysis/` | Figures and the scripts that regenerate them (`figures/`, `routing/`, `quantization/`) |
| `results/` | Profiles, interference and concurrency measurements, routing evaluations (`7-policies/`, `macro-team-mixed/`, ...) and KV-split runs |
| `traces/` | Replay traces (`phase2/` Poisson and on/off, `macro/` Azure-trace conversations) |
| `data/reuse/` | Multi-turn dialogue manifests and media for prefix reuse |
| `docs/` | Experiment write-ups and reproduction guide |
| `patches/` | llama.cpp patch reporting per-request stage timings |

## Setup

```bash
git clone https://github.com/Shofiya2003/multimodal-inference-router.git && cd multimodal-inference-router
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m pytest tests
```

Live runs need three Ubuntu CPU instances (`c7a.2xlarge`, `c7i.2xlarge`, `m8g.xlarge`) with `./src/run.sh qwen Q8_0`; the full cluster and seven-policy replay commands are in [`docs/reproduce.md`](docs/reproduce.md).

## Docs

- [Setup and reproduction](docs/reproduce.md)
- [Stage-aware routing results](docs/routing-stage.md)
- [Prefill/decode split](docs/phase2-split.md)
- [TPOT protection and resident prefix reuse](docs/routing-tpot-prefix-mvp.md)
- [Team macrobenchmark](docs/macrobenchmark.md)

## References

- ModServe: Modality- and Stage-Aware Resource Disaggregation for Scalable Multimodal Model Serving. [arXiv:2502.00937](https://arxiv.org/abs/2502.00937)
- Rocks, Pebbles, and Sand (RPS Serve). [arXiv:2603.26498](https://arxiv.org/abs/2603.26498)
- Qwen2.5-Omni-3B GGUF weights: [ggml-org/Qwen2.5-Omni-3B-GGUF](https://huggingface.co/ggml-org/Qwen2.5-Omni-3B-GGUF)
- llama.cpp: [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp)
