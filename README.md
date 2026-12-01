# Autonomous Self-Healing OSPF Network & Fault Management

An autonomous, proactive **NetDevOps / Self-Healing Routing** lab built with **Python (Netmiko)**, **FRRouting (OSPF)**, and **Containerlab**.

Standard link-state routing protocols like OSPF only react after a physical link completely drops (*reactive recovery*). This project introduces an autonomous Python telemetry agent that continuously monitors **latency (RTT)**, **packet loss**, and **interface CRC/RX error counters** across a redundant diamond topology. When soft-degradation begins—before the link actually goes down—the agent proactively adjusts OSPF interface costs symmetrically to shift traffic onto a healthy backup path, and automatically restores the primary path once stability is verified.

---

## Architecture & Topology

The lab separates the **Data Plane** (OSPF routing between routers and hosts) from an **Out-of-Band (OOB) Management Plane** (`172.20.20.0/24`) so the Python agent maintains uninterrupted SSH access even during severe primary link degradation.

```mermaid
graph LR
    PC1["PC1<br/>192.168.1.10"] --- R1["R1<br/>1.1.1.1"]
    R1 -- "Primary Link (eth1)<br/>10.0.12.0/30 | Cost: 10" --- R2["R2<br/>2.2.2.2"]
    R2 -- "Primary Link (eth2)<br/>10.0.24.0/30 | Cost: 10" --- R4["R4<br/>4.4.4.4"]
    R1 -- "Backup Link (eth2)<br/>10.0.13.0/30 | Cost: 50" --- R3["R3<br/>3.3.3.3"]
    R3 -- "Backup Link (eth2)<br/>10.0.34.0/30 | Cost: 50" --- R4
    R4 --- PC2["PC2<br/>192.168.2.10"]

    Agent(("Python Self-Healing Agent<br/>Netmiko SSH / OOB Mgmt")) -.->|"Telemetry & OSPF Cost Update"| R1
    Agent -.->|"Symmetric Cost Update"| R2
```

## Key Engineering Features

Proactive Soft-Failure Detection: Detects high latency (> 100 ms), packet loss (> 5%), and incremental CRC/RX error deltas (Δ > 0) before a hard link-down occurs.

Anti-Flapping Hysteresis: Requires 2 consecutive degraded polls to trigger failover and 4 consecutive healthy polls to trigger autonomous failback (auto-recovery).

Symmetric Routing Enforcement: Updates OSPF cost (10 -> 500) on both R1 and R2 endpoints simultaneously to prevent asymmetric forwarding paths.

Direct Link Probing: Probes the point-to-point neighbor IP (10.0.12.2) directly so primary link health remains measurable even while user traffic flows through the backup path (R3).

Telemetry Logging & Visualization: Records metrics to CSV and plots failover/failback timelines automatically.

## Tech Stack

Network Simulation: Containerlab + Docker (WSL2 / Linux)

Routing OS: FRRouting (frr:10.0.1) with OSPF (Area 0, Point-to-Point)

Automation & Telemetry: Python 3, Netmiko (SSH), Regex, unittest

Fault Injection: Linux Traffic Control (tc netem: delay, loss, corruption)

Visualization: Matplotlib

## Quick Start

1. Prerequisites

Linux or Windows 11 with WSL2 (Ubuntu)
Docker and Containerlab
Python 3.10+

2. Clone & Setup Python Environment

git clone git@github.com:fatihcukur/self-healing-ospf-network.git
cd self-healing-ospf-network
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

3. Build Router Image & Deploy Topology

docker build -t frr-ssh:latest topology
sudo containerlab deploy -t topology/topology.clab.yml

4. Run the Self-Healing Agent & Inject Faults
Terminal 1 (Start Agent):

source .venv/bin/activate
python3 agent/self_healing_agent.py

Terminal 2 (Continuous End-to-End Traffic):

docker exec -it clab-self-healing-pc1 ping 192.168.2.10

Terminal 3 (Inject & Clear Degradation on R1–R2):

./scripts/fault_injector.sh delay   # Adds 150ms latency -> triggers failover to R3
./scripts/fault_injector.sh heal    # Clears fault -> triggers auto-recovery to R2

5. Generate Chart & Run Unit Tests

python3 scripts/plot_metrics.py
python3 -m unittest discover -s tests -v

6. Clean Up Lab

sudo containerlab destroy -t topology/topology.clab.yml

## Experimental Results

The chart below demonstrates live telemetry captured during a fault-injection test. Once 150 ms latency is injected on R1-eth1, the agent confirms degradation across two polling cycles and updates OSPF costs (10 -> 500), shifting traffic to the backup path. After the fault is cleared, the agent verifies link stability and restores the primary path automatically.

## Project Structure

├── agent/
│   └── self_healing_agent.py   # Core telemetry, hysteresis & Netmiko OSPF controller
├── docs/
│   └── self_healing_results.png # Generated telemetry & failover chart
├── scripts/
│   ├── fault_injector.sh       # tc netem fault injection helper (delay, loss, corrupt, crc)
│   └── plot_metrics.py         # Matplotlib telemetry visualization script
├── tests/
│   └── test_agent.py           # Unit tests for telemetry parsers
├── topology/
│   ├── Dockerfile              # Custom FRR + OpenSSH + iproute2 image
│   ├── start.sh                # Container entrypoint
│   ├── topology.clab.yml       # Containerlab diamond topology definition
│   └── configs/                # FRR daemon & OSPF configurations (R1-R4)
└── requirements.txt