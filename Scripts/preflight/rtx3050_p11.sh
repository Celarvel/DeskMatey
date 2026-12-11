#!/usr/bin/env bash
# Rerun P11 alone on the RTX 3050 once the first chain is done. Borrows the GPU with the gate check and
# always restarts the wake proxy afterwards.
R=J:/Agent/projects/deskmatey-preflight
S=E:/DeskMatey/Scripts
PY=K:/cache/deskmatey/venv/Scripts/python.exe
PIPE="E:\Local LLM\Scripts\aipipe.ps1"
until grep -q "wake-proxy restarted" $R/logs/chain.log 2>/dev/null; do sleep 30; done
sleep 5
# gate: proceed only when no agent run and the model is asleep or idle
for i in $(seq 1 120); do
  g=$(curl -s -m 5 http://127.0.0.1:8080/_gate/ai/flat)
  echo "$g" | grep -q "^ai.agent=0" && echo "$g" | grep -q -E "^ai.phase_name=(asleep|idle)" && break
  sleep 30
done
powershell -NoProfile -File "$PIPE" -c "model unload" >> $R/logs/chain.log 2>&1
powershell -NoProfile -File "$PIPE" -c "stop wake-proxy" >> $R/logs/chain.log 2>&1
trap 'powershell -NoProfile -File "$PIPE" -c "start wake-proxy" >> $R/logs/chain.log 2>&1; echo "wake-proxy restarted after p11 $(date +%T)" >> $R/logs/chain.log' EXIT
echo "p11 rerun start $(date +%T)" >> $R/logs/chain.log
python $S/gpu_governor.py --luid 0x0001bd5d --cap 95 --log $R/logs/gov_p11.log -- $PY $S/preflight/p11_opd_loop.py > $R/logs/p11.log 2>&1
echo "p11 rc=$? $(date +%T)" >> $R/logs/chain.log
