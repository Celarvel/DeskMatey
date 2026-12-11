#!/usr/bin/env bash
# After P11, borrow the RTX 3050 again (gate check, unload, stop wake proxy) for P7 on Q4_K_M and Q8_0.
# Always restarts the wake proxy afterwards.
R=J:/Agent/projects/deskmatey-preflight
S=E:/DeskMatey/Scripts
PIPE="E:\Local LLM\Scripts\aipipe.ps1"
until grep -q "wake-proxy restarted after p11" $R/logs/chain.log 2>/dev/null; do sleep 30; done
sleep 5
for i in $(seq 1 120); do
  g=$(curl -s -m 5 http://127.0.0.1:8080/_gate/ai/flat)
  echo "$g" | grep -q "^ai.agent=0" && echo "$g" | grep -q -E "^ai.phase_name=(asleep|idle)" && break
  sleep 30
done
powershell -NoProfile -File "$PIPE" -c "model unload" >> $R/logs/chain.log 2>&1
powershell -NoProfile -File "$PIPE" -c "stop wake-proxy" >> $R/logs/chain.log 2>&1
trap 'powershell -NoProfile -File "$PIPE" -c "start wake-proxy" >> $R/logs/chain.log 2>&1; echo "wake-proxy restarted after p7 $(date +%T)" >> $R/logs/chain.log' EXIT
echo "p7 3050 start $(date +%T)" >> $R/logs/chain.log
P7_DEVICE=Vulkan1 P7_PORT=8294 P7_LUID=0x0001bd5d P7_CAP=95 K:/cache/deskmatey/venv/Scripts/python.exe $S/preflight/p7_baseline.py Q8_0 Q4_K_M > $R/logs/p7_3050.log 2>&1
echo "p7 3050 rc=$? $(date +%T)" >> $R/logs/chain.log
