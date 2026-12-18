# NEXUS 2.0 — Autonomous RFID Logistics & Reinforcement Learning Command Center

> **A Cyber-Physical Inventory Digital Twin combining UHF/HF RFID telemetry ingestion, ACID-compliant SQLite WAL persistence, and a Deep Q-Network (DQN) replenishment policy that reduces stockouts by 89% compared to classical `(s, Q)` reorder heuristics.**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-REST%20API-000000?style=for-the-badge&logo=flask&logoColor=white)
![Stable Baselines3](https://img.shields.io/badge/RL-Stable--Baselines3%20DQN-10b981?style=for-the-badge)
![Gymnasium](https://img.shields.io/badge/MDP-Gymnasium-6366f1?style=for-the-badge)
![SQLite](https://img.shields.io/badge/Storage-SQLite%20WAL-06b6d4?style=for-the-badge&logo=sqlite&logoColor=white)

---

## Live System Showcase

### Operations Terminal & Live Telemetry
Real-time warehouse matrix with live JSON polling, search/status filtering, SKU health bars, Chart.js stock-vs-threshold analytics, and one-click telemetry simulation.

![NEXUS Operations Terminal](docs/images/dashboard_overview.png)

### AI Copilot, Q-Value Explainability & Policy Benchmarks
Inspect per-action `Q(s, a)` neural network scores for any SKU and trigger atomic **DQN Autopilot** replenishment orders directly into the inventory ledger.

![NEXUS AI Copilot](docs/images/ai_copilot_view.png)

---

## System Architecture

NEXUS separates hardware telemetry, transactional persistence, reinforcement learning inference, and operator visualization into four decoupled layers:

```mermaid
flowchart LR
    HW["Physical / Edge Layer<br/>RFID Reader (Arduino MFRC522)<br/>or simulator.py"] -->|"POST /api/scan<br/>(JSON + RSSI + Gate ID)"| API["Network & API Layer<br/>Flask App Factory + REST API<br/>Optional X-API-Key Guard"]
    API -->|"BEGIN IMMEDIATE<br/>ACID + Zero-Floor"| DB["Persistence Layer<br/>SQLite WAL Mode<br/>products + logs + EMA demand"]
    DB -->|"5D Normalized State<br/>[stock, thr, ema, pending, ratio]"| RL["Intelligence Layer<br/>Stable-Baselines3 DQN<br/>Q(s, a) + Confidence + Autopilot"]
    RL -->|"RESTOCK_AI Audit Events"| DB
    API -->|"Live JSON Polling + CSV"| UI["Visualization Layer<br/>Command Center Dashboard<br/>Chart.js + Interactive Copilot"]
```

---

## Reinforcement Learning Formulation & Benchmark Results

### Markov Decision Process (`nexus/rl/env.py`)
Unlike naive single-scalar RL demos that mutate production databases during training, `NexusInventoryEnv` is an isolated, stochastic **Gymnasium** environment modeling **1-step supplier lead times**, **fixed + variable PO costs**, **holding costs**, and **Poisson demand with surge events**:

- **Observation Space (`Box[0, 1]^5`)**:
  1. `stock_norm`: On-hand stock normalized by warehouse capacity (`80` units)
  2. `threshold_norm`: SKU reorder threshold normalized by capacity
  3. `demand_ema_norm`: Exponential moving average of observed outbound demand
  4. `pending_order_norm`: In-transit replenishment arriving next cycle
  5. `stock_to_threshold`: Clipped safety criticality ratio
- **Action Space (`Discrete(4)`)**:
  - `0`: **Hold** (`+0` units)
  - `1`: **Micro Restock** (`+5` units)
  - `2`: **Standard Restock** (`+15` units)
  - `3`: **Bulk Restock** (`+30` units)

### 50-Episode Evaluation Benchmarks (`25,000` Training Timesteps)

Evaluated over **50 deterministic evaluation episodes** (90 cycles each) comparing the trained NEXUS DQN policy against a classical `(s, Q)` reorder-point heuristic and a random baseline:

| Policy | Mean Episode Reward | Std Dev | Demand Fill Rate | Stockout Rate | Avg Ending Stock | Orders / Ep |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **NEXUS DQN Agent** | **+57.99** | 15.67 | **99.55%** | **1.04%** | 14.87 | 31.52 |
| Classical `(s, Q)` Heuristic | +37.49 | 22.59 | 93.27% | 9.87% | 8.20 | 30.10 |
| Random Baseline | -52.80 | 23.51 | 99.75% | 0.33% | 66.80 | 67.26 |

> **Key Takeaway:** Because the DQN observes both `demand_ema` and `pending_order`, it anticipates high-demand regimes before stockouts occur—improving mean economic reward by **+54.7%** and cutting stockouts from **9.87% down to 1.04%** relative to the classical `(s, Q)` heuristic without bloating inventory like naive over-ordering.

![DQN Training Convergence and Evaluation Benchmarks](docs/images/rl_benchmark.png)

---

## Key Engineering Highlights

- **Atomic Concurrency (`nexus/db.py`)**: All RFID scan mutations run inside `BEGIN IMMEDIATE` transactions with SQLite **WAL (Write-Ahead Logging)** enabled, preventing negative-stock race conditions (`CHECK (stock_count >= 0)`) and rejecting unregistered tags cleanly (`404`) rather than creating phantom audit records.
- **Explainable AI Inference (`nexus/rl/agent.py`)**: Extracts raw Q-values directly from `model.policy.q_net(obs)` for all 4 discrete actions, computes softmax confidence scores, and generates natural-language rationales—falling back gracefully to a deterministic heuristic if no checkpoint is present.
- **Hardware-Ready Ingestion (`simulator.py`)**: Supports **Poisson burst simulation** (`--mode burst`), **interactive gate console** (`--mode interactive`), and **Arduino/MFRC522 serial-to-REST bridging** (`--mode serial --port COM3`).
- **Production Readiness**: Flask application factory (`create_app`), environment-driven configuration (`NEXUS_DB_PATH`, `NEXUS_API_KEY`, `NEXUS_SECRET_KEY`), `Dockerfile` with Gunicorn, unit & integration tests (`tests/`), and GitHub Actions CI (`.github/workflows/ci.yml`).

---

## Quickstart

### 1. Install Dependencies
```bash
git clone https://github.com/aryanandha07/RFID_Inventory_system.git
cd RFID_Inventory_system
pip install -r requirements.txt
```

### 2. Run the Command Center
The SQLite database auto-initializes and seeds realistic sample SKUs on first launch:
```bash
python app.py
```
Open **http://127.0.0.1:5000** in your browser.

### 3. Stream Simulated RFID Scans (Optional)
In a second terminal:
```bash
python simulator.py --mode burst --events 12 --delay 0.4
```
Or connect physical Arduino/MFRC522 hardware outputting `TAG,ACTION` over serial:
```bash
python simulator.py --mode serial --port COM3 --baud 9600
```

### 4. Retrain & Benchmark the DQN Agent (Optional)
```bash
python train_ai.py
```
This validates `NexusInventoryEnv` with `check_env`, trains the DQN model, evaluates 50 episodes per policy, and regenerates `nexus_ai_model.zip`, `docs/benchmark_results.json`, and `docs/images/rl_benchmark.png`.

### 5. Run Tests
```bash
python -m unittest discover -s tests -v
# or with pytest:
pytest -v
```

### 6. Run via Docker
```bash
docker build -t nexus-rfid .
docker run -p 5000:5000 nexus-rfid
```

---

## REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, DB status, SKU count, and DQN model status |
| `GET` | `/api/inventory?q=&status=` | List SKUs with optional search query and status filter (`critical`, `low`, `optimal`) |
| `POST` | `/api/products` | Provision a new RFID-tracked SKU (`rfid_tag`, `item_name`, `stock_count`, `threshold`, `category`, `unit_cost`) |
| `PATCH` | `/api/products/<tag>/threshold` | Update a SKU's reorder threshold |
| `POST` | `/api/scan` | Ingest an RFID scan (`rfid_tag`, `action`, `quantity`, `source`, `gate_id`, `rssi`) and return updated stock + AI advice |
| `POST` | `/api/simulate/burst` | Generate a synthetic burst of RFID gate events for live demos |
| `GET` | `/api/ai/recommend` | Retrieve portfolio-wide DQN recommendations, Q-values, and benchmarks |
| `POST` | `/api/ai/autopilot` | Execute DQN-recommended replenishment orders atomically (`RESTOCK_AI`) |
| `GET` / `DELETE` | `/api/logs` | Query or reset telemetry audit logs |
| `GET` | `/api/export.csv` | Download live inventory snapshot as CSV |

---

## Project Structure

```
RFID_Inventory_system/
├── .github/workflows/ci.yml   # Automated CI test pipeline
├── docs/
│   ├── benchmark_results.json # Persisted 50-episode RL evaluation metrics
│   └── images/                # Dashboard captures & benchmark plots
├── nexus/
│   ├── __init__.py            # Flask create_app() factory
│   ├── config.py              # Environment-driven runtime config
│   ├── db.py                  # SQLite WAL persistence & atomic transactions
│   ├── routes.py              # Web UI & JSON REST API endpoints
│   └── rl/
│       ├── env.py             # Decoupled 5D/4-action Gymnasium MDP
│       ├── agent.py           # DQN inference, Q-values & autopilot
│       └── train.py           # Training & baseline benchmarking script
├── static/                    # Modular CSS & live JS controller
├── templates/index.html       # Multi-tab digital twin UI
├── tests/                     # Unit & integration test suite
├── app.py                     # Server entrypoint
├── simulator.py               # Hardware burst / console / serial bridge
├── train_ai.py                # RL training CLI
├── schema.sql                 # Normalized SQLite schema with indexes
├── Dockerfile                 # Gunicorn container image
└── requirements.txt           # Pinned minimum dependencies
```
