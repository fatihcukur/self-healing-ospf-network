#!/usr/bin/env bash
# R1 -> R2 (eth1) ana hattına kontrollü arıza enjekte etmek ve temizlemek için yardımcı script

CONTAINER="clab-self-healing-r1"
IFACE="eth1"

case "$1" in
  delay)
    echo "[*] R1 ($IFACE) hattına 150ms gecikme ekleniyor..."
    docker exec "$CONTAINER" tc qdisc replace dev "$IFACE" root netem delay 150ms 20ms
    ;;
  loss)
    echo "[*] R1 ($IFACE) hattına %20 paket kaybı ekleniyor..."
    docker exec "$CONTAINER" tc qdisc replace dev "$IFACE" root netem loss 20%
    ;;
  corrupt)
    echo "[*] R1 ($IFACE) hattına %15 paket bozulması (corruption) ekleniyor..."
    docker exec "$CONTAINER" tc qdisc replace dev "$IFACE" root netem corrupt 15%
    ;;
  crc)
    echo "[*] R1 ($IFACE) üzerinde simüle CRC hata artışı tetikleniyor (+5 CRC)..."
    docker exec "$CONTAINER" bash -c '
      FILE="/tmp/sim_crc_errors"
      CUR=$(cat "$FILE" 2>/dev/null || echo 0)
      echo $((CUR + 5)) > "$FILE"
    '
    ;;
  heal)
    echo "[+] Tüm yapay arızalar temizleniyor, hat normale dönüyor..."
    docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || true
    ;;
  status)
    echo "=== R1 ($IFACE) Trafik Kontrol (tc) Durumu ==="
    docker exec "$CONTAINER" tc qdisc show dev "$IFACE"
    echo "=== R1 ($IFACE) Gerçek Çekirdek Hata Sayaçları ==="
    docker exec "$CONTAINER" bash -c "
      echo -n 'rx_crc_errors: '; cat /sys/class/net/$IFACE/statistics/rx_crc_errors
      echo -n 'rx_errors:     '; cat /sys/class/net/$IFACE/statistics/rx_errors
      echo -n 'sim_crc:       '; cat /tmp/sim_crc_errors 2>/dev/null || echo 0
    "
    ;;
  *)
    echo "Kullanım: ./scripts/fault_injector.sh {delay|loss|corrupt|crc|heal|status}"
    exit 1
    ;;
esac