import csv
import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

CSV_FILE = "logs/metrics.csv"
OUTPUT_IMG = "docs/self_healing_results.png"

RTT_THRESHOLD = 100.0
LOSS_THRESHOLD = 5.0


def generate_chart() -> None:
    if not os.path.isfile(CSV_FILE):
        print(f"Hata: {CSV_FILE} bulunamadı. Önce ajanı çalıştırıp veri toplayın.")
        return

    timestamps = []
    rtts = []
    losses = []
    crc_deltas = []
    paths = []

    with open(CSV_FILE, mode="r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            timestamps.append(row["timestamp"].split(" ")[-1])
            rtt_val = float(row["avg_rtt_ms"])
            rtts.append(None if rtt_val >= 9999.0 else rtt_val)
            losses.append(float(row["packet_loss_pct"]))
            crc_deltas.append(int(row["crc_delta"]))
            paths.append(row["active_path"])

    if not timestamps:
        print("Hata: CSV dosyası boş.")
        return

    x = list(range(len(timestamps)))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    fig.suptitle(
        "Self-Healing OSPF Agent — Link Telemetry & Autonomous Failover",
        fontsize=13,
        fontweight="bold",
    )

    backup_labeled = False
    for i, path in enumerate(paths):
        if "BACKUP" in path:
            label = "Backup Path Active (R1-R3-R4)" if not backup_labeled else None
            ax1.axvspan(i - 0.5, i + 0.5, color="orange", alpha=0.2, label=label)
            ax2.axvspan(i - 0.5, i + 0.5, color="orange", alpha=0.2)
            backup_labeled = True

    # Üst Grafik: Gecikme (RTT)
    ax1.plot(x, rtts, marker="o", linewidth=2, color="#1f77b4", label="Primary Link RTT (ms)")
    ax1.axhline(RTT_THRESHOLD, color="red", linestyle="--", linewidth=1.5, label=f"RTT Threshold ({RTT_THRESHOLD} ms)")
    ax1.set_ylabel("Average RTT (ms)")
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right")

    # Alt Grafik: Paket Kaybı (%) ve CRC Artışı
    ax2.plot(x, losses, marker="s", linewidth=2, color="#d62728", label="Packet Loss (%)")
    ax2.axhline(LOSS_THRESHOLD, color="darkred", linestyle="--", linewidth=1.2, label=f"Loss Threshold ({LOSS_THRESHOLD}%)")
    ax2.bar(x, crc_deltas, width=0.4, color="purple", alpha=0.6, label="CRC Error Delta")
    ax2.set_ylabel("Loss (%) / CRC Delta")
    ax2.set_xlabel("Time (HH:MM:SS)")
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="upper right")

    # X ekseni etiketleri
    step = max(1, len(timestamps) // 10)
    ax2.set_xticks(x[::step])
    ax2.set_xticklabels(timestamps[::step], rotation=30, ha="right")

    os.makedirs(os.path.dirname(OUTPUT_IMG), exist_ok=True)
    plt.tight_layout()
    plt.savefig(OUTPUT_IMG, dpi=150)
    print(f"[+] Grafik başarıyla oluşturuldu: {OUTPUT_IMG}")


if __name__ == "__main__":
    generate_chart()