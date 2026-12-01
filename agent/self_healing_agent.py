import csv
import logging
import os
import re
import time
from datetime import datetime
from netmiko import ConnectHandler

# ==========================================
# CONFIGURATION & THRESHOLDS
# ==========================================
R1_DEVICE = {
    "device_type": "linux",
    "host": "172.20.20.11",
    "username": "admin",
    "password": "admin123",
}

R2_DEVICE = {
    "device_type": "linux",
    "host": "172.20.20.12",
    "username": "admin",
    "password": "admin123",
}

PRIMARY_IFACE = "eth1"
R2_LINK_IP = "10.0.12.2"       # Direct point-to-point IP on R2

# Health thresholds
MAX_RTT_MS = 100.0             # Trigger if average latency > 100 ms
MAX_LOSS_PCT = 5.0             # Trigger if packet loss > 5%
MAX_CRC_DELTA = 0              # Trigger if any new CRC/RX errors appear

# OSPF Cost values
NORMAL_COST = 10
DEGRADED_COST = 500

# Hysteresis (Anti-flapping) settings
FAILOVER_STREAK = 2            # Consecutive bad polls before rerouting
RECOVERY_STREAK = 4            # Consecutive good polls before failback
POLL_INTERVAL_SEC = 5          # Seconds between health checks

LOG_DIR = "logs"
CSV_FILE = os.path.join(LOG_DIR, "metrics.csv")

# ==========================================
# LOGGING SETUP
# ==========================================
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, "agent.log")),
    ],
)


# ==========================================
# TELEMETRY PARSING FUNCTIONS
# ==========================================
def parse_ping_output(output: str) -> tuple[float, float]:
    """Extract packet loss (%) and average RTT (ms) from Linux ping output."""
    loss_pct = 100.0
    avg_rtt = 9999.0

    loss_match = re.search(r"(\d+(?:\.\d+)?)%\s+packet loss", output)
    if loss_match:
        loss_pct = float(loss_match.group(1))

    rtt_match = re.search(r"min/avg/max(?:/mdev)?\s*=\s*[\d.]+/([\d.]+)/", output)
    if rtt_match:
        avg_rtt = float(rtt_match.group(1))

    return loss_pct, avg_rtt


def collect_metrics(device: dict) -> tuple[float, float, int]:
    """SSH into R1 to probe the R1-R2 link and read interface error counters."""
    with ConnectHandler(**device) as conn:
        # 5 fast ICMP probes directly across the R1-R2 link
        ping_out = conn.send_command(f"sudo ping -c 5 -W 1 -i 0.2 {R2_LINK_IP}")

        # Read kernel RX CRC/error counters + optional simulated CRC counter
        crc_cmd = (
            f"awk '{{s+=$1}} END {{print s}}' "
            f"/sys/class/net/{PRIMARY_IFACE}/statistics/rx_crc_errors "
            f"/sys/class/net/{PRIMARY_IFACE}/statistics/rx_errors "
            f"2>/dev/null; "
            f"cat /tmp/sim_crc_errors 2>/dev/null || echo 0"
        )
        crc_out = conn.send_command(crc_cmd)

    loss_pct, avg_rtt = parse_ping_output(ping_out)

    # Sum all numeric lines returned by the counter command
    total_crc = sum(int(num) for num in re.findall(r"\d+", crc_out))
    return loss_pct, avg_rtt, total_crc


# ==========================================
# OSPF REMEDIATION FUNCTION
# ==========================================
def set_ospf_cost(device: dict, interface: str, cost: int, router_name: str) -> None:
    """Update OSPF interface cost on an FRR router via Netmiko + vtysh."""
    cmd = (
        f'sudo vtysh -c "configure terminal" '
        f'-c "interface {interface}" '
        f'-c "ip ospf cost {cost}"'
    )
    with ConnectHandler(**device) as conn:
        conn.send_command(cmd)
    logging.warning(f"ACTION -> {router_name} ({interface}) OSPF cost updated to {cost}")


def log_metrics_csv(rtt: float, loss: float, crc_delta: int, active_path: str) -> None:
    """Append telemetry snapshot to CSV for graphing and reporting."""
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, mode="a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "avg_rtt_ms", "packet_loss_pct", "crc_delta", "active_path"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            round(rtt, 2),
            round(loss, 2),
            crc_delta,
            active_path,
        ])


# ==========================================
# MAIN SELF-HEALING LOOP
# ==========================================
def run_agent() -> None:
    prev_crc = None
    is_rerouted = False
    bad_streak = 0
    good_streak = 0

    logging.info("Self-Healing OSPF Agent started. Monitoring primary link (R1 <-> R2)...")
    logging.info(
        f"Thresholds -> RTT > {MAX_RTT_MS}ms | Loss > {MAX_LOSS_PCT}% | CRC Delta > {MAX_CRC_DELTA}"
    )

    try:
        while True:
            try:
                loss_pct, avg_rtt, current_crc = collect_metrics(R1_DEVICE)

                # Calculate new errors since last poll (delta)
                crc_delta = 0 if prev_crc is None else max(0, current_crc - prev_crc)
                prev_crc = current_crc

                active_path = "BACKUP (R1-R3-R4)" if is_rerouted else "PRIMARY (R1-R2-R4)"
                log_metrics_csv(avg_rtt, loss_pct, crc_delta, active_path)

                degraded = (
                    avg_rtt > MAX_RTT_MS
                    or loss_pct > MAX_LOSS_PCT
                    or crc_delta > MAX_CRC_DELTA
                )

                status_tag = "DEGRADED" if degraded else "HEALTHY"
                logging.info(
                    f"[{status_tag}] RTT: {avg_rtt:.2f}ms | Loss: {loss_pct:.1f}% | "
                    f"CRC Δ: {crc_delta} | Path: {active_path}"
                )

                if degraded:
                    bad_streak += 1
                    good_streak = 0
                    if not is_rerouted and bad_streak >= FAILOVER_STREAK:
                        logging.error(
                            "Primary link degradation confirmed! Triggering autonomous failover..."
                        )
                        set_ospf_cost(R1_DEVICE, PRIMARY_IFACE, DEGRADED_COST, "R1")
                        set_ospf_cost(R2_DEVICE, PRIMARY_IFACE, DEGRADED_COST, "R2")
                        is_rerouted = True
                else:
                    good_streak += 1
                    bad_streak = 0
                    if is_rerouted and good_streak >= RECOVERY_STREAK:
                        logging.info(
                            "Primary link stabilized! Triggering autonomous failback..."
                        )
                        set_ospf_cost(R1_DEVICE, PRIMARY_IFACE, NORMAL_COST, "R1")
                        set_ospf_cost(R2_DEVICE, PRIMARY_IFACE, NORMAL_COST, "R2")
                        is_rerouted = False

            except Exception as exc:
                logging.error(f"Telemetry/SSH error: {exc}")

            time.sleep(POLL_INTERVAL_SEC)

    except KeyboardInterrupt:
        logging.info("Agent stopped cleanly by user.")


if __name__ == "__main__":
    run_agent()