#!/usr/bin/env bash
# After the P7 RTX 3050 job, borrow the GPU again (gate check, unload, stop wake proxy) for the JEPA J0 rerun.
# Always restarts the wake proxy afterwards.
R=J:/Agent/projects/deskmatey-preflight
S=E:/DeskMatey/Scripts
PIPE="E:\Local LLM\Scripts\aipipe.ps1"
until grep -q "wake-proxy restarted after p7" $R/logs/chain.log 2>/dev/null; do sleep 30; done
sleep 5
for i in $(seq 1 120); do
  g=$(curl -s -m 5 http://127.0.0.1:8080/_gate/ai/flat)
  echo "$g" | grep -q "^ai.agent=0" && echo "$g" | grep -q -E "^ai.phase_name=(asleep|idle)" && break
  sleep 30
done
powershell -NoProfile -File "$PIPE" -c "model unload" >> $R/logs/chain.log 2>&1
powershell -NoProfile -File "$PIPE" -c "stop wake-proxy" >> $R/logs/chain.log 2>&1
trap 'powershell -NoProfile -File "$PIPE" -c "start wake-proxy" >> $R/logs/chain.log 2>&1; echo "wake-proxy restarted after j0 $(date +%T)" >> $R/logs/chain.log' EXIT
echo "j0 start $(date +%T)" >> $R/logs/chain.log
python $S/gpu_governor.py --luid 0x0001bd5d --cap 95 --log $R/logs/gov_j0.log -- K:/cache/deskmatey/venv/Scripts/python.exe $S/preflight/p12_persona_jepa.py j0 > $R/logs/p12_j0.log 2>&1
echo "j0 rc=$? $(date +%T)" >> $R/logs/chain.log
