#!/usr/bin/env bash
# P6 + P8 on the RX 6600 (Vulkan0): quant and KV-cache KL divergence vs the F16 model.
# Every llama.cpp call runs under gpu_governor.py (cap 80%). Output: $R/results/kld/*.txt + summary.json
set -u
R=${R:-J:/Agent/projects/deskmatey-preflight}
B=$R/bin/llama-vulkan
M=$R/models/gguf-mtp
K=K:/cache/deskmatey/kld
S=$(dirname "$0")/..
GOV="python $S/gpu_governor.py --luid 0x00019925 --cap 80"
OUT=$R/results/kld; mkdir -p $OUT $K
DEV="--device Vulkan0 -ngl 99 -fa on -t 8"

mk_multi() {  # multilingual corpus from Tatoeba (cmn, jpn, kor, rus), 400 lines each
  [ -f $R/evaltext/multi.txt ] && return
  for l in cmn jpn kor rus; do cut -f3 J:/Agent/cache/tatoeba/${l}_sentences.tsv | shuf -n 400 --random-source=<(yes); done > $R/evaltext/multi.txt
}
mk_multi

run() {  # name corpus ctx chunks model extra...
  local name=$1 corpus=$2 ctx=$3 chunks=$4 model=$5; shift 5
  local base=$K/base_${corpus}_${ctx}.kld
  if [ ! -f $base ]; then
    $GOV --log $OUT/gov_base_${corpus}.log -- $B/llama-perplexity.exe -m $M/Qwen3.5-0.8B-F16.gguf -f $R/evaltext/$corpus.txt \
      -c $ctx --chunks $chunks $DEV --kl-divergence-base $base > $OUT/base_${corpus}_${ctx}.txt 2>&1
  fi
  [ -f $OUT/${name}.txt ] && grep -q "Mean    KLD" $OUT/${name}.txt && return
  $GOV --log $OUT/gov_${name}.log -- $B/llama-perplexity.exe -m $model -f $R/evaltext/$corpus.txt -c $ctx --chunks $chunks $DEV \
    --kl-divergence-base $base --kl-divergence "$@" > $OUT/${name}.txt 2>&1
}

cp -n $R/evaltext/wiki.test.raw $R/evaltext/wiki.txt 2>/dev/null
for corpus in wiki multi; do
  ch=12; [ $corpus = multi ] && ch=8
  # P8: weight quants vs F16 (KV f16)
  for q in Q8_0 Q4_K_M Q4_0; do run p8_${q}_${corpus} $corpus 2048 $ch $M/Qwen3.5-0.8B-$q.gguf; done
  # P6: KV cache types on the F16 model
  for kv in q8_0 q4_0; do run p6_kv_${kv}_${corpus} $corpus 2048 $ch $M/Qwen3.5-0.8B-F16.gguf -ctk $kv -ctv $kv; done
  # shipping combo: Q4_0 weights + q4_0 KV
  run combo_Q4_0_kvq4_${corpus} $corpus 2048 $ch $M/Qwen3.5-0.8B-Q4_0.gguf -ctk q4_0 -ctv q4_0
done

python - "$OUT" <<'EOF'
import sys, re, glob, json, os
out = sys.argv[1]; res = {}
for f in sorted(glob.glob(os.path.join(out, "*.txt"))):
    t = open(f, encoding="utf-8", errors="ignore").read(); n = os.path.basename(f)[:-4]
    g = lambda p: (m := re.search(p, t)) and m.group(1)
    res[n] = {"ppl": g(r"Mean PPL\(Q\)\s*:\s*([\d.]+)") or g(r"Final estimate: PPL = ([\d.]+)"),
              "ppl_base": g(r"Mean PPL\(base\)\s*:\s*([\d.]+)"),
              "kld_mean": g(r"Mean    KLD:\s*([\d.]+)"), "kld_99": g(r"99\.0%   KLD:\s*([\d.]+)"),
              "top1_same": g(r"Same top p:\s*([\d.]+)")}
json.dump(res, open(os.path.join(out, "summary.json"), "w"), indent=1); print(json.dumps(res, indent=1))
EOF
echo KLD_DONE
