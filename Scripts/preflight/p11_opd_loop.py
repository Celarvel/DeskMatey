"""P11: on-policy distillation loop with Qwen3.5-2B as stand-in teacher (CPU, fp32) and the 0.8B student
(LoRA, RTX 3050). Per step: 8 prompts x 2 samples x 128 tokens sampled from the student, scored by the teacher
on the student's own tokens, sampled-token reverse-KL policy gradient (advantage = log p_T - log p_S).

Logs per step: mean length, EOS rate, repetition (distinct 3-grams), reverse-KL estimate, contract validity.
Pass: 50 steps with no collapse (length not pinned to 0 or max, repetition not rising, KL falling or flat).
"""
import json, os, random, sys, time, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from deskmatey.contract import tools, check_turn
import torch
torch.cuda.set_per_process_memory_fraction(0.95)
from transformers import AutoTokenizer, AutoModelForImageTextToText
from peft import LoraConfig, get_peft_model
import inspect
import transformers.models.qwen3_5.modeling_qwen3_5 as _Q


def _cpu_safe(name):
    """fla's Triton kernels only take CUDA tensors; the CPU teacher must use the torch reference path."""
    fast = getattr(_Q, name); ref = inspect.unwrap(fast)

    def g(*a, **k):
        t = a[0] if a else next(v for v in k.values() if torch.is_tensor(v))
        return (ref if t.device.type == "cpu" else fast)(*a, **k)
    setattr(_Q, name, g)


for _n in ["torch_chunk_gated_delta_rule", "torch_recurrent_gated_delta_rule", "causal_conv1d_fn", "causal_conv1d_update"]:
    if hasattr(_Q, _n):
        _cpu_safe(_n)

R = os.environ.get("R", "J:/Agent/projects/deskmatey-preflight")
S_PATH, T_PATH = f"{R}/models/Qwen3.5-0.8B", f"{R}/models/Qwen3.5-2B"
OUT = f"{R}/results/p11.json"
STEPS, NP, NS, NEW = int(os.environ.get("STEPS", 50)), 8, 2, 128
ANIMS = ["idle", "wave", "sleep", "jump", "think"]
res = {"config": {"steps": STEPS, "prompts": NP, "samples": NS, "max_new": NEW, "teacher": "Qwen3.5-2B fp32 CPU"}, "steps": []}

tok = AutoTokenizer.from_pretrained(S_PATH)
ttok = AutoTokenizer.from_pretrained(T_PATH)
# token alignment: same vocab and same template output => teacher scores the student's exact ids
res["alignment"] = {"same_vocab": tok.get_vocab() == ttok.get_vocab(), "vocab": len(tok)}

PROMPTS = []


def enc(t, msgs):
    text = t.apply_chat_template(msgs, tools=tools(ANIMS), add_generation_prompt=True, tokenize=False, enable_thinking=False)
    return list(t(text, add_special_tokens=False)["input_ids"])


rnd = random.Random(1)
users = ["hi!", "I'm so tired of this bug", "chào bạn, hôm nay thế nào?", "what are you doing?", "[event] build failed: 3 tests",
         "[event] idle 45 min, 01:30 local time", "tell me a joke", "write me a 2000 word essay on rome", "今日は何する？", "[event] music started"]
for i in range(64):
    sysm = f"You are {rnd.choice(['Pip', 'Mochi', 'Byte', 'Nox'])}, a small desktop pet. Speak in short lines, in the user's language. Use tools; one say at most, or stay_silent."
    msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": rnd.choice(users)}]
    ids = enc(tok, msgs)
    tids = enc(ttok, msgs)
    res["alignment"].setdefault("template_ids_equal", True)
    res["alignment"]["template_ids_equal"] &= (ids == tids)
    PROMPTS.append(ids)

dev = "cuda"
student = AutoModelForImageTextToText.from_pretrained(S_PATH, dtype=torch.bfloat16).to(dev)
student.gradient_checkpointing_enable()
student.enable_input_require_grads()
student = get_peft_model(student, LoraConfig(r=16, lora_alpha=32, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"], lora_dropout=0.0))
teacher = AutoModelForImageTextToText.from_pretrained(T_PATH, dtype=torch.float32).eval()
torch.set_num_threads(max(4, os.cpu_count() - 4))
opt = torch.optim.AdamW([p for p in student.parameters() if p.requires_grad], lr=5e-5)
eos = tok.convert_tokens_to_ids("<|im_end|>")


def distinct3(seq):
    g = [tuple(seq[i:i + 3]) for i in range(len(seq) - 2)]
    return len(set(g)) / max(1, len(g))


def token_logps(model, full, plen, device, grad):
    """log p(token_t | <t) for completion positions only."""
    x = torch.tensor([full], device=device)
    with torch.set_grad_enabled(grad):
        logits = model(input_ids=x).logits[0, plen - 1:-1].float()
        lp = torch.log_softmax(logits, -1)
        return lp.gather(-1, x[0, plen:, None])[:, 0]


t0 = time.time()
for step in range(STEPS):
    st = time.time()
    batch = rnd.sample(PROMPTS, NP)
    student.eval()
    samples = []
    with torch.no_grad():
        for p in batch:
            x = torch.tensor([p] * NS, device=dev)
            g = student.generate(input_ids=x, attention_mask=torch.ones_like(x), do_sample=True, temperature=1.0, top_p=1.0,
                                 max_new_tokens=NEW, eos_token_id=eos, pad_token_id=eos)
            for row in g:
                c = row[len(p):].tolist()
                if eos in c:
                    c = c[:c.index(eos) + 1]
                samples.append((p, c))
    gen_s = time.time() - st
    # teacher scoring on CPU
    tt = time.time()
    t_lp = [token_logps(teacher, p + c, len(p), "cpu", False) for p, c in samples]
    teach_s = time.time() - tt
    student.train()
    opt.zero_grad()
    kls, n_tok = [], sum(len(c) for _, c in samples)
    for (p, c), tl in zip(samples, t_lp):
        sl = token_logps(student, p + c, len(p), dev, True)
        adv = (tl.to(dev) - sl.detach())          # per-token reverse-KL advantage
        loss = -(adv * sl).sum() / n_tok
        loss.backward()
        kls.append(float(-adv.mean()))
    torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
    opt.step()
    lens = [len(c) for _, c in samples]
    texts = [tok.decode(c, skip_special_tokens=False) for _, c in samples]
    valid = [check_turn(t.replace("<|im_end|>", ""), ANIMS)["valid"] for t in texts]
    row = {"step": step, "len_mean": sum(lens) / len(lens), "len_max_hits": sum(l >= NEW for l in lens), "eos_rate": sum(eos in c for _, c in samples) / len(samples),
           "distinct3": round(sum(distinct3(c) for _, c in samples) / len(samples), 3), "rkl": round(sum(kls) / len(kls), 4),
           "valid_rate": sum(valid) / len(valid), "gen_s": round(gen_s), "teacher_s": round(teach_s), "step_s": round(time.time() - st),
           "vram_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2)}
    if step % 10 == 0:
        row["sample"] = texts[0][:300]
    res["steps"].append(row); print(json.dumps(row)[:400], flush=True)
    json.dump(res, open(OUT, "w"), indent=1)

s = res["steps"]
first, last = s[:5], s[-5:]
avg = lambda rows, k: sum(r[k] for r in rows) / len(rows)
res["verdict"] = {"rkl_first5": avg(first, "rkl"), "rkl_last5": avg(last, "rkl"), "len_first5": avg(first, "len_mean"), "len_last5": avg(last, "len_mean"),
                  "distinct3_first5": avg(first, "distinct3"), "distinct3_last5": avg(last, "distinct3"),
                  "collapse": avg(last, "len_mean") < 5 or avg(last, "len_max_hits") > NP * NS * 0.8 or avg(last, "distinct3") < 0.5,
                  "minutes": round((time.time() - t0) / 60, 1)}
json.dump(res, open(OUT, "w"), indent=1); print("P11_DONE", json.dumps(res["verdict"]))
