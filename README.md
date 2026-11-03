# Replication Package: Tail-Latency Amplification & Coupled Thread-Pool Saturation in Cloud Microservice Call Graphs

Official artifact and replication repository for the research manuscript:
> **"Tail-Latency Amplification and Coupled Thread-Pool Saturation in Cloud Microservice Call Graphs, with Deadline-Aware Overload Control"**  
> *International Journal of Wavelets, Multiresolution and Information Processing (IJWMIP)*, World Scientific Publishing Company.

### Authors
- **Devarsh Patel** (First Author) — *School of Computer Science and Engineering (SCOPE), Vellore Institute of Technology (VIT), Vellore, Tamil Nadu, 632014, India* (`devarsh.patel2024@vitstudent.ac.in`)
- **Ranjithkumar S** (Corresponding Author) — *School of Computer Science and Engineering (SCOPE), Vellore Institute of Technology (VIT), Vellore, Tamil Nadu, 632014, India* (`ranjithkumar.s@vit.ac.in`)

---

## 1. Overview & Key Findings

In cloud microservice meshes, synchronous communication forces upstream worker threads to block until downstream dependencies return, forming coupled holding-time queues that suffer from catastrophic tail-latency amplification and premature worker-pool saturation.

This repository contains the complete analytical formulations ($G/G/m$ queueing networks with Clark moment $M_2$ variance propagation), process-per-vertex gRPC benchmark testbed, DAC-Shed overload controller, raw traces from 540 physical runs spanning 18 topologies, and automated reproduction scripts.

### Core Discoveries:
1. **Severe Tail Amplification ($2.8\times\text{--}20.5\times$):** Empirical P99.9 latency reaches $2.8\times\text{--}8.1\times$ the critical-path median sum across 17 topologies, surging to **$20.5\times$** for a width-eight in-cast pattern under open-loop Poisson arrivals.
2. **Premature CPU Underutilization Saturation (9.2%–10.3%):** Synchronous service chains collapse due to thread-pool exhaustion at only **$9.2\%\text{--}10.3\%$ host CPU utilization**—long before hardware limits are reached. Saturation horizons contract steeply with dependency depth ($\Theta^*$ drops from $312\text{ req/s}$ at depth 2 down to $77\text{ req/s}$ at depth 8). In contrast, asynchronous and hybrid concurrency runtimes exhibit zero saturation within evaluated arrival ranges.
3. **Analytical Coupling vs. Independence:** Uncoupled $G/G/m$ holding-time approximations fail with a median absolute percentage error (MdAPE) of **$38.0\%$** (and up to $61.2\%$ at high load). Propagating waiting-time variance and Clark moments ($M_2$) collapses prediction error to **$9.6\%$**, matching continuous discrete-event simulation (DES) ($10.1\%$).
4. **DAC-Shed Overload Protection:** Under injected capacity faults, our Deadline-Aware Capacity Shedding (DAC-Shed) controller eliminates late completions (**$<1.0\%$**) while capping P99.9 latency below **$260\text{ ms}$**. Conversely, static circuit breaking, naive retries, and state-of-the-art baselines (DAGOR, Breakwater) permit $20\%\text{--}82\%$ late completions and latency spikes exceeding $2.7\text{ s}$.
5. **Observability Overhead:** Distributed tracing instrumentation introduces $4.3\text{--}10.6\text{ ms}$ of latency inflation near saturation boundaries.

---

## 2. Directory Structure

```
replication_package_R4/
├── README.md                          # Comprehensive replication documentation
├── LICENSE                            # MIT License
├── requirements.txt                   # Pinned Python dependencies
├── reproduce_all.sh                   # One-click master script: models, tables, figures & paper
├── verify_models.py                   # Automated assertion check of analytical models & SLA bounds
├── proto/                             # Protocol buffer wire contracts
│   └── mesh.proto                     # Inter-service gRPC RPC & telemetry interface
├── go_vertex/                         # High-performance Go microservice vertex implementation
│   ├── main.go                        # Service process entrypoint
│   ├── work.go                        # Synthetic compute & memory kernel
│   └── meshpb/                        # Generated gRPC stubs
├── src/                               # Core benchmark harness & analytical models
│   ├── analytical_dag_model.py        # G/G/m holding-time coupled queueing model
│   ├── moment_model.py                # Clark moment (M2) variance propagation
│   ├── des_holding_model.py           # Discrete-event simulation (DES) engine
│   ├── overload_controller.py         # DAC-Shed, Breakwater, and DAGOR implementations
│   ├── run_campaign.py                # Process-per-vertex multi-service runner
│   ├── host_gate.py                   # Quiet-host load gate enforcement (U <= 1.0 cores)
│   └── analysis_phases35.py           # Statistical aggregation of execution traces
├── scripts/                           # Model comparison and plotting routines
│   ├── make_model_comparison.py       # Rebuilds model accuracy tables & figures
│   ├── plot_controller_comparison.py  # Generates publication vector plots
│   └── run_journal_final_checks.py    # Offline post-hoc sensitivity audits
├── results/                           # Raw empirical traces & metrics (448 MB)
│   ├── metrics/                       # Aggregated CSV tables & model outputs
│   ├── figures/                       # Publication vector PDFs (fig01 to fig11)
│   └── raw_traces/                    # Request-level parquet logs for 540 runs (Phases 1-5)
├── tables/                            # Publication LaTeX tables (tab01 to tab16)
├── literature/                        # Verified BibTeX database
└── paper/                             # Publication manuscript source
    ├── main.tex                       # World Scientific IJWMIP LaTeX source
    ├── main.pdf                       # Typeset 46-page publication PDF
    ├── sections/                      # Modular LaTeX section files (01 to 10)
    ├── ws-ijwmip.cls                  # Official IJWMIP LaTeX2e document class
    ├── ws-ijwmip.bst                  # World Scientific numeric BibTeX style
    └── compile_paper.sh               # Deterministic build script (tectonic / pdflatex)
```

---

## 3. Quick Start & Reproduction

### Prerequisites
- Python 3.10+ with `pip`
- Go 1.21+ (optional, only if recompiling the Go microservice vertex)
- `tectonic` or standard TeX Live (for compiling the manuscript PDF)

### Installation
```bash
# Clone the repository
git clone https://github.com/RaffeOP/Tail_Latency_Amplification_in_Cloud_Microservice_Call_Graphs.git
cd Tail_Latency_Amplification_in_Cloud_Microservice_Call_Graphs

# Install Python dependencies
pip install -r requirements.txt
```

### End-to-End Reproduction (One Command)
Run the master script to reproduce all analytical models, re-verify all empirical SLA bounds, regenerate all LaTeX tables and figures, and compile the final PDF:

```bash
./reproduce_all.sh
```

### Standalone Model Verification
To verify the analytical models and overload control guarantees directly:

```bash
python3 verify_models.py
```
Expected output:
```
========================================================================
 Running Empirical & Analytical Model Assertions for R4 (IJWMIP)
========================================================================
OK   M2 Tail-Latency Model MdAPE: 9.5% (target: ~9.6%)
OK   DES Discrete-Event Simulation MdAPE: 11.1% (target: ~10.1%)
OK   DAC-Shed Late Completions Under Slowdown: 0.5% (< 1.0% SLA guarantee)
OK   DAC-Shed P99.9 Latency: 256.6 ms (< 260 ms target)
OK   Phase 1 Physical Shape Experiments Verified: 18 call graph configurations
========================================================================
 ALL VERIFICATIONS PASSED: 100% concordance with manuscript claims.
========================================================================
```

---

## 4. Compiling the Manuscript PDF

```bash
cd paper
./compile_paper.sh
# Generates paper/main.pdf formatted for IJWMIP (9.75" x 6.5" trim, ws-ijwmip.cls)
```

---

## 5. Citation

```bibtex
@article{patel2026taillatency,
  title={Tail-Latency Amplification and Coupled Thread-Pool Saturation in Cloud Microservice Call Graphs, with Deadline-Aware Overload Control},
  author={Patel, Devarsh and Ranjithkumar, S},
  journal={International Journal of Wavelets, Multiresolution and Information Processing},
  year={2026},
  publisher={World Scientific}
}
```

---

## 6. License
This project is open-sourced under the [MIT License](LICENSE).
