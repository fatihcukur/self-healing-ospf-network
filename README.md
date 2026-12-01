# Autonomous Self-Healing OSPF Network & Fault Management

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![FRRouting](https://img.shields.io/badge/FRRouting-OSPF-2E8B57?style=flat)
![Containerlab](https://img.shields.io/badge/Containerlab-Network%20as%20Code-0A66C2?style=flat)
![Docker](https://img.shields.io/badge/Docker-WSL2-2496ED?style=flat&logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

An autonomous, proactive **NetDevOps / Self-Healing Routing** lab built with **Python (Netmiko)**, **FRRouting (OSPF)**, and **Containerlab**.

Standard link-state routing protocols such as OSPF react only after a physical interface goes completely down (*reactive recovery*). This project implements a Python telemetry agent that continuously monitors **latency (RTT)**, **packet loss**, and **interface CRC/RX error counters** across a redundant diamond topology. When soft link degradation begins—before a hard failure occurs—the agent proactively adjusts OSPF interface costs symmetrically to shift traffic to a healthy backup path, then automatically restores the primary path once stability is confirmed.

---

## Architecture & Topology

The lab isolates the **Data Plane** (OSPF Area 0 forwarding) from an **Out-of-Band (OOB) Management Plane** (`172.20.20.0/24`) so the Python agent maintains reliable SSH access even under severe primary-link degradation.

```mermaid
flowchart TB
    PC1["PC1<br/>192.168.1.10/24"] --- R1["R1 (1.1.1.1)"]
    R1 ---|"eth1 • 10.0.12.0/30<br/>Primary (Cost: 10)"| R2["R2 (2.2.2.2)<br/>Primary Path"]
    R1 ---|"eth2 • 10.0.13.0/30<br/>Backup (Cost: 50)"| R3["R3 (3.3.3.3)<br/>Backup Path"]
    R2 ---|"eth2 • 10.0.24.0/30<br/>Cost: 10"| R4["R4 (4.4.4.4)"]
    R3 ---|"eth2 • 10.0.34.0/30<br/>Cost: 50"| R4
    R4 --- PC2["PC2<br/>192.168.2.10/24"]

    Agent(("Python Self-Healing Agent<br/>Netmiko SSH • OOB Mgmt")) -.->|"Telemetry & Cost Update"| R1
    Agent -.->|"Symmetric Cost Update"| R2
```

### IP Addressing Plan

| Node | Role | OOB Mgmt (`eth0`) | Loopback | Data Interfaces |
|---|---|---|---|---|
| **R1** | Edge Router | `172.20.20.11` | `1.1.1.1/32` | `eth1`: `10.0.12.1/30` (Cost 10) • `eth2`: `10.0.13.1/30` (Cost 50) • `eth3`: `192.168.1.1/24` |
| **R2** | Primary Core | `172.20.20.12` | `2.2.2.2/32` | `eth1`: `10.0.12.2/30` (Cost 10) • `eth2`: `10.0.24.1/30` (Cost 10) |
| **R3** | Backup Core | `172.20.20.13` | `3.3.3.3/32` | `eth1`: `10.0.13.2/30` (Cost 50) • `eth2`: `10.0.34.1/30` (Cost 50) |
| **R4** | Edge Router | `172.20.20.14` | `4.4.4.4/32` | `eth1`: `10.0.24.2/30` (Cost 10) • `eth2`: `10.0.34.2/30` (Cost 50) • `eth3`: `192.168.2.1/24` |
| **PC1** | Source Host | `172.20.20.21` | — | `eth1`: `192.168.1.10/24` (GW: `192.168.1.1`) |
| **PC2** | Target Host | `172.20.20.22` | — | `eth1`: `192.168.2.10/24` (GW: `192.168.2.1`) |

---

## Key Engineering Features

* **Proactive Soft-Failure Detection:** Identifies high latency (`> 100 ms`), packet loss (`> 5%`), and incremental CRC/RX error deltas (`Δ > 0`) before a physical link drops.
* **Anti-Flapping Hysteresis:** Requires **2** consecutive degraded polls to trigger failover and **4** consecutive healthy polls to perform autonomous failback (auto-recovery).
* **Symmetric Routing Enforcement:** Updates OSPF interface costs (`10 -> 500`) on both `R1` and `R2` simultaneously to prevent asymmetric forwarding paths.
* **Direct Link Probing:** Probes the point-to-point neighbor IP (`10.0.12.2`) directly so primary link health remains measurable even while user traffic flows across the backup path (`R3`).
* **Automated Telemetry & Testing:** Logs time-series metrics to CSV, plots failover/failback timelines with Matplotlib, and validates parsers with Python `unittest`.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Network Simulation** | Containerlab + Docker (WSL2 / Ubuntu Linux) |
| **Routing OS** | FRRouting (`frr:10.0.1`) — OSPF Area 0 (`point-to-point`) |
| **Automation & Telemetry** | Python 3, Netmiko (SSH), Regex, `unittest` |
| **Fault Injection** | Linux Traffic Control (`tc netem`: delay, loss, corruption) |
| **Visualization** | Matplotlib |

---

## Quick Start

### 1. Prerequisites
* Linux or Windows 11 with **WSL2 (Ubuntu)**
* **Docker** and **Containerlab**
* **Python 3.10+**

### 2. Clone & Configure Python Environment
```bash
git clone git@github.com:fatihcukur/self-healing-ospf-network.git
cd self-healing-ospf-network
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Build Custom FRR Image & Deploy Lab
```bash
docker build -t frr-ssh:latest topology
sudo containerlab deploy -t topology/topology.clab.yml
```

### 4. Run the Agent & Simulate Link Degradation

**Terminal 1 — Start the Self-Healing Agent:**
```bash
source .venv/bin/activate
python3 agent/self_healing_agent.py
```

**Terminal 2 — Generate Continuous End-to-End Traffic:**
```bash
docker exec -it clab-self-healing-pc1 ping 192.168.2.10
```

**Terminal 3 — Inject & Clear Faults on Primary Link (`R1-eth1`):**
```bash
./scripts/fault_injector.sh delay   # Injects 150ms delay -> triggers failover to R3
./scripts/fault_injector.sh loss    # Injects 20% packet loss
./scripts/fault_injector.sh heal    # Clears faults -> triggers auto-recovery to R2
```

### 5. Generate Performance Chart & Run Unit Tests
```bash
source .venv/bin/activate
python3 scripts/plot_metrics.py
python3 -m unittest discover -s tests -v
```

### 6. Destroy Lab Environment
```bash
sudo containerlab destroy -t topology/topology.clab.yml
```

---

## Experimental Results

The chart below captures live telemetry during a controlled latency-injection experiment. After `150 ms` delay is injected on `R1-eth1`, the agent confirms degradation across two polling cycles and raises OSPF interface costs (`10 -> 500`), shifting end-to-end traffic onto the backup path (shaded orange region). Once the fault is cleared, the agent verifies link stability across four cycles and autonomously restores the primary path.

![Self-Healing OSPF Telemetry Results](docs/self_healing_results.png)

---

## Project Structure

```text
self-healing-ospf-network/
├── agent/
│   └── self_healing_agent.py      # Telemetry collector, hysteresis engine & Netmiko OSPF controller
├── docs/
│   └── self_healing_results.png   # Generated telemetry & failover timeline chart
├── scripts/
│   ├── fault_injector.sh          # tc netem fault injection helper (delay, loss, corrupt, crc)
│   └── plot_metrics.py            # Matplotlib chart generator
├── tests/
│   └── test_agent.py              # Unit tests for telemetry parsers
├── topology/
│   ├── Dockerfile                 # Custom FRR + OpenSSH + iproute2 router image
│   ├── start.sh                   # Container entrypoint (sshd + FRR)
│   ├── topology.clab.yml          # Containerlab diamond topology definition
│   └── configs/                   # FRR daemon & OSPF configurations (R1-R4)
└── requirements.txt
```

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
