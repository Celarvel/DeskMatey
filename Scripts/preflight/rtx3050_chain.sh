#!/usr/bin/env bash
# Waits for P9 to finish, then runs P11 and P12 on the RTX 3050 under the governor (cap 95%).
# Always restarts the Local LLM wake proxy at the end, also on failure.
R=J:/Agent/projects/deskmatey-preflight
S=E:/DeskMatey/Scripts
PY=K:/cache/deskmatey/venv/Scripts/python.exe
GOV="python $S/gpu_governor.py --luid 0x0001bd5d --cap 95"
restore() { powershell -NoProfile -File "E:\Local LLM\Scripts\aipipe.ps1" -c "start wake-proxy" >> $R/logs/chain.log 2>&1; echo "wake-proxy restarted $(date +%T)" >> $R/logs/chain.log; }
trap restore EXIT
until grep -q "^GOVERNOR" $R/logs/p9.log 2>/dev/null; do sleep 30; done
echo "p9 finished $(date +%T)" >> $R/logs/chain.log
$GOV --log $R/logs/gov_p11.log -- $PY $S/preflight/p11_opd_loop.py > $R/logs/p11.log 2>&1
echo "p11 rc=$? $(date +%T)" >> $R/logs/chain.log
$GOV --log $R/logs/gov_p12.log -- $PY $S/preflight/p12_persona_jepa.py > $R/logs/p12.log 2>&1
echo "p12 rc=$? $(date +%T)" >> $R/logs/chain.log
