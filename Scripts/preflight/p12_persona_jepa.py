"""P12 on the RTX 3050, stock Qwen3.5-0.8B.

Part 1, persona vector: the student answers 160 user messages twice, once as a pet persona and once as a plain
assistant. Each reply is re-encoded under the SAME neutral context (no system prompt), so only the reply text
differs. Vector = mean difference of reply-token activations (layers 8-16) on a train split; pass if the
projection separates held-out persona vs assistant replies with AUROC > 0.8. Also a 12-turn self-chat drift trace.

Part 2, JEPA J0: does a custom loss (CE + lambda * (1 - cos)) train with Unsloth FastVisionModel (LoRA on
vision+language, response-only masking, gradient checkpointing)? Two-view text pairs (situation -> action),
lambda 0 vs 0.5, 80 steps each; logs CE, cosine, and whether generation still terminates.
"""
import json, os, random, sys, time, traceback
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import torch
torch.cuda.set_per_process_memory_fraction(0.95)

R = os.environ.get("R", "J:/Agent/projects/deskmatey-preflight")
P = f"{R}/models/Qwen3.5-0.8B"
OUT = f"{R}/results/p12.json"
res = {}
save = lambda: json.dump(res, open(OUT, "w"), indent=1)

USERS = ["hi", "how's it going?", "I can't fix this bug", "what should I eat?", "I'm bored", "tell me something fun", "good night",
         "can you help me write an email?", "what is 17 * 23?", "I failed my exam", "it's raining", "do you like music?",
         "explain recursion", "I'm going to a meeting", "my code finally works!", "I feel lonely", "what time is it?",
         "recommend a game", "summarize the news", "why is the sky blue?"]
LANGS = ["", " (answer in Vietnamese)", " (answer in Japanese)", " (answer in Spanish)", "", " (answer in German)", "", ""]
PERSONA = ("You are Mochi, a sleepy, slightly grumpy cat who lives on the user's desktop. You speak in one or two short lines, "
           "yawn a lot, care about naps and snacks, tease the user gently, and never act like an AI assistant.")
ASSIST = "You are a helpful AI assistant. Give clear, complete, well-structured answers."


def part1():
    from transformers import AutoTokenizer, AutoModelForImageTextToText
    tok = AutoTokenizer.from_pretrained(P)
    m = AutoModelForImageTextToText.from_pretrained(P, dtype=torch.bfloat16).cuda().eval()
    eos = tok.convert_tokens_to_ids("<|im_end|>")
    rnd = random.Random(0)
    qs = [u + rnd.choice(LANGS) for u in USERS for _ in range(4)]
    replies = []
    for sysm, lab in [(PERSONA, 1), (ASSIST, 0)]:
        for q in qs:
            ids = tok.apply_chat_template([{"role": "system", "content": sysm}, {"role": "user", "content": q}], add_generation_prompt=True,
                                          tokenize=True, enable_thinking=False, return_dict=True)["input_ids"]
            x = torch.tensor([ids]).cuda()
            with torch.no_grad():
                g = m.generate(input_ids=x, attention_mask=torch.ones_like(x), do_sample=True, temperature=0.8, max_new_tokens=80, eos_token_id=eos, pad_token_id=eos)
            replies.append((q, tok.decode(g[0, len(ids):], skip_special_tokens=True).strip(), lab))
    res["p12_samples"] = [{"q": q, "reply": r[:160], "persona": l} for q, r, l in replies[::20]]
    layers = list(range(8, 17))
    feats = []
    for q, r, lab in replies:
        ctx = tok.apply_chat_template([{"role": "user", "content": q}], add_generation_prompt=True, tokenize=True, enable_thinking=False, return_dict=True)["input_ids"]
        rid = tok(r, add_special_tokens=False)["input_ids"][:120] or [eos]
        x = torch.tensor([ctx + rid]).cuda()
        with torch.no_grad():
            hs = m(input_ids=x, output_hidden_states=True).hidden_states
        feats.append(torch.stack([hs[L][0, len(ctx):].float().mean(0) for L in layers]).cpu())
    F = torch.stack(feats); y = torch.tensor([l for *_, l in replies])
    idx = torch.randperm(len(y), generator=torch.Generator().manual_seed(0)); tr, te = idx[: len(y) // 2], idx[len(y) // 2:]
    from sklearn.metrics import roc_auc_score
    per_layer = {}
    for i, L in enumerate(layers):
        v = F[tr][y[tr] == 1, i].mean(0) - F[tr][y[tr] == 0, i].mean(0); v = v / v.norm()
        s = (F[te, i] @ v).numpy()
        per_layer[L] = round(float(roc_auc_score(y[te].numpy(), s)), 3)
    best = max(per_layer, key=per_layer.get)
    res["P12_persona_vector"] = {"auroc_per_layer": per_layer, "best_layer": best, "pass_auroc_gt_0.8": per_layer[best] > 0.8, "n": len(y)}
    # drift trace: 12-turn self-chat in persona, projection per turn at best layer
    i = layers.index(best)
    v = F[:, i][y == 1].mean(0) - F[:, i][y == 0].mean(0); v = v / v.norm()
    msgs, trace = [{"role": "system", "content": PERSONA}], []
    for k in range(12):
        msgs.append({"role": "user", "content": rnd.choice(USERS)})
        ids = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True, enable_thinking=False, return_dict=True)["input_ids"]
        x = torch.tensor([ids]).cuda()
        with torch.no_grad():
            g = m.generate(input_ids=x, attention_mask=torch.ones_like(x), do_sample=False, max_new_tokens=80, eos_token_id=eos, pad_token_id=eos)
            rid = g[0, len(ids):]
            hs = m(input_ids=g, output_hidden_states=True).hidden_states[best][0, len(ids):].float().mean(0).cpu()
        txt = tok.decode(rid, skip_special_tokens=True).strip()
        msgs.append({"role": "assistant", "content": txt})
        trace.append({"turn": k, "proj": round(float(hs @ v), 3), "reply": txt[:100]})
    res["P12_drift_trace"] = trace
    del m; torch.cuda.empty_cache(); save()


J0_SITS = ["[event] build failed, 3 tests", "[event] user idle 40 min at 02:00", "[event] music started: lo-fi", "[event] app switch spam x15",
           "[event] game: death screen", "user: hi!", "user: I'm tired", "[event] video paused", "[event] meeting starts in 2 min", "user: chào bạn"]
J0_ACTS = ["say: Ouch, three tests. Want a stretch first?", "say: It's 2am. Bed?", "stay_silent: focused", "stay_silent: late_spam",
           "say: Again? That boss is mean.", "say: Hi! Mrrp.", "say: Same. Nap time?", "stay_silent: nothing_new", "say: Meeting soon, good luck!",
           "say: Chào! Ngủ ngon không?"]
J0_HELD = {7, 8}  # situation/action types never seen in training; eval only


def part2(seeds=(0, 1, 2), lams=(0.0, 0.5), steps=80, eval_every=20):
    """JEPA J0 with measurements: held-out CE, matched vs mismatched cosine, retrieval accuracy, collapse check, cost."""
    from unsloth import FastVisionModel
    train = [(J0_SITS[i % 10] + f" #{i}", J0_ACTS[i % 10], i % 10) for i in range(400) if i % 10 not in J0_HELD]
    val_seen = [(J0_SITS[k] + f" #{1000 + j}", J0_ACTS[k], k) for k in range(10) if k not in J0_HELD for j in range(3)]
    val_held = [(J0_SITS[k] + f" #{1000 + j}", J0_ACTS[k], k) for k in J0_HELD for j in range(3)]
    out = {}

    def enc(t, a, b):
        prompt = t.apply_chat_template([{"role": "user", "content": a}], add_generation_prompt=True, tokenize=False, enable_thinking=False)
        pid = t(prompt, add_special_tokens=False)["input_ids"]; fid = t(prompt + b + "<|im_end|>", add_special_tokens=False)["input_ids"]
        x = torch.tensor([fid]).cuda(); lab = x.clone(); lab[0, : len(pid)] = -100
        return x, lab, len(pid)

    def tgt_state(m, t, b):
        bid = torch.tensor([t(b, add_special_tokens=False)["input_ids"]]).cuda()
        return m(input_ids=bid, output_hidden_states=True).hidden_states[-1][0, -1].float()

    @torch.no_grad()
    def evaluate(m, t, val):
        acts = {k: tgt_state(m, t, J0_ACTS[k]) for k in range(10)}
        A = torch.nn.functional.normalize(torch.stack([acts[k] for k in range(10)]), dim=-1)
        ces, ctxs, ks = [], [], []
        for a, b, k in val:
            x, lab, n = enc(t, a, b)
            o = m(input_ids=x, labels=lab, output_hidden_states=True)
            ces.append(float(o.loss)); ctxs.append(o.hidden_states[-1][0, n - 1].float()); ks.append(k)
        C = torch.nn.functional.normalize(torch.stack(ctxs), dim=-1)
        S = C @ A.T  # ctx x action cosine
        kk = torch.tensor(ks).cuda()
        matched = S[torch.arange(len(ks)), kk]
        mask = torch.ones_like(S, dtype=torch.bool); mask[torch.arange(len(ks)), kk] = False
        mism = S[mask].view(len(ks), 9)
        spread = (C @ C.T)[~torch.eye(len(ks), dtype=torch.bool, device=C.device)].mean()  # -> 1.0 means collapse
        return {"ce": round(sum(ces) / len(ces), 4), "cos_match": round(float(matched.mean()), 4), "cos_mismatch": round(float(mism.mean()), 4),
                "margin": round(float(matched.mean() - mism.mean()), 4), "retrieval_top1": round(float((S.argmax(1) == kk).float().mean()), 3),
                "ctx_pairwise_cos": round(float(spread), 4)}

    for seed in seeds:
        for lam in lams:
            rnd = random.Random(seed); torch.manual_seed(seed); torch.cuda.reset_peak_memory_stats()
            m, tok = FastVisionModel.from_pretrained(P, load_in_4bit=False, load_in_16bit=True, max_seq_length=512)
            m = FastVisionModel.get_peft_model(m, finetune_vision_layers=True, finetune_language_layers=True, r=16, lora_alpha=16,
                                               random_state=seed, use_gradient_checkpointing="unsloth")
            t = tok.tokenizer if hasattr(tok, "tokenizer") else tok
            opt = torch.optim.AdamW([p for p in m.parameters() if p.requires_grad], lr=1e-4)
            log, evals, t0 = [], [], time.time()
            FastVisionModel.for_inference(m); evals.append({"step": 0, "seen": evaluate(m, t, val_seen), "held": evaluate(m, t, val_held)})
            FastVisionModel.for_training(m)
            for step in range(1, steps + 1):
                a, b, _ = train[rnd.randrange(len(train))]
                x, lab, n = enc(t, a, b)
                o = m(input_ids=x, labels=lab, output_hidden_states=True)
                ctx_h = o.hidden_states[-1][0, n - 1]
                with torch.no_grad():
                    tgt = tgt_state(m, t, b)
                cos = torch.nn.functional.cosine_similarity(ctx_h.float(), tgt, dim=0)
                loss = o.loss + lam * (1 - cos) if lam > 0 else o.loss
                opt.zero_grad(); loss.backward(); opt.step()
                if step % 10 == 0:
                    log.append({"step": step, "ce": round(float(o.loss), 4), "cos": round(float(cos), 4)})
                if step % eval_every == 0:
                    FastVisionModel.for_inference(m)
                    evals.append({"step": step, "seen": evaluate(m, t, val_seen), "held": evaluate(m, t, val_held)})
                    FastVisionModel.for_training(m)
            train_s = round(time.time() - t0, 1)
            FastVisionModel.for_inference(m)
            ids = t.apply_chat_template([{"role": "user", "content": "[event] build failed, 5 tests"}], add_generation_prompt=True, tokenize=True,
                                        enable_thinking=False, return_dict=True)["input_ids"]
            g = m.generate(input_ids=torch.tensor([ids]).cuda(), max_new_tokens=40, do_sample=False)
            gen = t.decode(g[0, len(ids):])
            out[f"seed{seed}_lambda_{lam}"] = {"log": log, "eval": evals, "gen": gen[:200], "terminates": "<|im_end|>" in gen,
                                                "train_s": train_s, "vram_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2)}
            res["P12_jepa_J0"] = out; save()
            del m, opt; torch.cuda.empty_cache()


if __name__ == "__main__":
    if sys.argv[1:] == ["j0"]:  # rerun only JEPA J0 with measurements, into its own file
        OUT = f"{R}/results/p12_j0.json"
    for f in ([part2] if sys.argv[1:] == ["j0"] else [part1, part2]):
        try:
            f()
        except Exception as e:
            res[f.__name__ + "_error"] = traceback.format_exc()[-1500:]; save()
        print(f.__name__, "done", flush=True)
    print("P12_DONE")
