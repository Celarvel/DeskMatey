"""P9: Unsloth dry run on the RTX 3050. 1k toy samples, LoRA with vision layers on, response-only
mask over image tokens, MTP head training, merge, GGUF with mmproj + MTP head, load in llama.cpp.

Run with the DeskMatey venv. Writes results/p9.json; each step records ok/error so later steps still run.
"""
import json, os, random, sys, time, traceback, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from deskmatey.contract import tools, assistant_message

R = os.environ.get("R", "J:/Agent/projects/deskmatey-preflight")
BASE = f"{R}/models/Qwen3.5-0.8B"
OUT = f"{R}/p9"; os.makedirs(OUT, exist_ok=True)
RES = {"started": time.strftime("%F %T")}
ANIMS = ["idle", "wave", "sleep", "jump", "think", "dance"]


def save():
    json.dump(RES, open(f"{R}/results/p9.json", "w"), indent=1, default=str)


def step(name):
    def deco(fn):
        def run(*a, **k):
            t = time.time()
            try:
                v = fn(*a, **k); RES[name] = {"ok": True, "s": round(time.time() - t, 1), **(v if isinstance(v, dict) else {})}
                return v
            except Exception as e:
                RES[name] = {"ok": False, "s": round(time.time() - t, 1), "error": repr(e)[:800], "tb": traceback.format_exc()[-2000:]}
                return None
            finally:
                save(); print(name, json.dumps(RES[name], default=str)[:600], flush=True)
        return run
    return deco


import torch
torch.cuda.set_per_process_memory_fraction(0.95)
from PIL import Image, ImageDraw


def toy_image(i):
    im = Image.new("RGB", (896, 504), (30 + i % 40, 30, 40)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 896, 28], fill=(60, 60, 70)); d.text((8, 8), f"main.py - editor {i}", fill=(220, 220, 220))
    for k in range(14):
        d.text((40, 40 + k * 30), f"def f{k}(x): return x * {k + i % 7}", fill=(150 + k * 5, 200, 120))
    if i % 3 == 0:
        d.rectangle([0, 440, 896, 504], fill=(120, 20, 20)); d.text((10, 460), "Error: test_failed", fill=(255, 255, 255))
    return im.resize((448, 252))


def toy_samples(n=1000):
    rnd = random.Random(0); out = []
    for i in range(n):
        sysmsg = {"role": "system", "content": "You are Pip, a sleepy cat desktop pet. Short replies, in the user's language. Animations: " + ", ".join(ANIMS)}
        if i % 3 == 0:
            user = {"role": "user", "content": [{"type": "image", "image": toy_image(i)},
                                                 {"type": "text", "text": "[view_latest result] What do you see?"}]}
            calls = [("say", {"text": "A red error at the bottom. Tests failing again?"}), ("set_mood", {"mood": "worried", "intensity": "0.4"})]
        elif i % 3 == 1:
            user = {"role": "user", "content": [{"type": "text", "text": rnd.choice(["hi pip", "chào Pip", "are you awake?", "今日は疲れた"])}]}
            calls = [("say", {"text": rnd.choice(["Mrrp. Hello.", "Chào bạn!", "Barely awake.", "お疲れさま。"])}), ("set_animation", {"name": rnd.choice(ANIMS)})]
        else:
            user = {"role": "user", "content": [{"type": "text", "text": "[event] app_switch code.exe -> chrome.exe x12 in 30s"}]}
            calls = [("stay_silent", {"reason": "late_spam"})]
        a = assistant_message(calls)
        out.append({"messages": [sysmsg, user, a]})
    return out


@step("load")
def load():
    global model, tok
    from unsloth import FastVisionModel
    model, tok = FastVisionModel.from_pretrained(BASE, load_in_4bit=False, load_in_16bit=True, max_seq_length=2048)
    model = FastVisionModel.get_peft_model(model, finetune_vision_layers=True, finetune_language_layers=True,
                                           finetune_attention_modules=True, finetune_mlp_modules=True,
                                           r=16, lora_alpha=16, lora_dropout=0, bias="none", random_state=0)
    return {"vram_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2), "type": type(model).__name__}


@step("mask_check")
def mask_check():
    from unsloth.trainer import UnslothVisionDataCollator
    global coll, data
    data = toy_samples()
    coll = UnslothVisionDataCollator(model, tok, train_on_responses_only=True,
                                     instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")
    b = coll([data[0], data[1], data[2]])
    ids, lab = b["input_ids"], b["labels"]
    img = 248056
    img_tokens = int((ids == img).sum()); img_trained = int(((ids == img) & (lab != -100)).sum())
    text = tok.tokenizer.decode(ids[0][lab[0] != -100]) if hasattr(tok, "tokenizer") else ""
    trained_frac = float((lab != -100).float().mean())
    full = (tok.tokenizer if hasattr(tok, "tokenizer") else tok).decode(ids[0])
    assert img_tokens > 0, "no image tokens in batch"
    assert img_trained == 0, "image tokens are trained"
    return {"image_tokens": img_tokens, "image_tokens_trained": img_trained, "trained_fraction": round(trained_frac, 3),
            "trained_text_sample0": text[:400], "full_sample0_tail": full[-700:], "keys": list(b.keys())}


@step("sft")
def sft():
    from unsloth import FastVisionModel
    from trl import SFTTrainer, SFTConfig
    FastVisionModel.for_training(model)
    tr = SFTTrainer(model=model, tokenizer=tok, data_collator=coll, train_dataset=data,
                    args=SFTConfig(per_device_train_batch_size=2, gradient_accumulation_steps=4, max_steps=60,
                                   learning_rate=2e-4, logging_steps=5, optim="adamw_torch", bf16=True,
                                   output_dir=f"{OUT}/sft", report_to="none", remove_unused_columns=False,
                                   dataset_text_field="", dataset_kwargs={"skip_prepare_dataset": True}, max_length=2048,
                                   save_strategy="no"))
    st = tr.train()
    losses = [h["loss"] for h in tr.state.log_history if "loss" in h]
    return {"losses": losses, "runtime_s": st.metrics.get("train_runtime"), "vram_peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2)}


@step("mtp")
def mtp():
    from unsloth import FastVisionModel, get_mtp_head, UnslothMTPTrainer, MTPTrainingArguments
    FastVisionModel.for_inference(model)
    head = get_mtp_head(model, source=BASE, dtype=torch.bfloat16)
    t = tok.tokenizer if hasattr(tok, "tokenizer") else tok
    rows = []
    for s in data[1::3][:200]:
        msgs = [{"role": m["role"], "content": m["content"] if isinstance(m["content"], str) else " ".join(c.get("text", "") for c in m["content"])} | ({"tool_calls": m["tool_calls"]} if "tool_calls" in m else {}) for m in s["messages"]]
        ids = t.apply_chat_template(msgs, tools=tools(ANIMS), tokenize=True)
        ids = ids["input_ids"] if isinstance(ids, dict) else ids
        rows.append({"input_ids": ids, "labels": ids})
    tr = UnslothMTPTrainer(model=head, target_model=model, processing_class=t, train_dataset=rows,
                           args=MTPTrainingArguments(output_dir=f"{OUT}/mtp", per_device_train_batch_size=2, max_steps=30,
                                                     learning_rate=1e-4, logging_steps=5, report_to="none", save_strategy="no",
                                                     remove_unused_columns=False, bf16=True))
    tr.train()
    return {"log": [h for h in tr.state.log_history if "loss" in h][-6:]}


@step("merge")
def merge():
    model.save_pretrained_merged(f"{OUT}/merged", tok, save_method="merged_16bit")
    files = os.listdir(f"{OUT}/merged")
    from safetensors import safe_open
    mtp = 0
    for f in files:
        if f.endswith(".safetensors"):
            with safe_open(f"{OUT}/merged/{f}", "pt") as h:
                mtp += sum(1 for k in h.keys() if "mtp" in k)
    return {"files": files, "mtp_tensors_in_merged": mtp}


@step("gguf")
def gguf():
    py, conv = sys.executable, "K:/cache/deskmatey/llama.cpp-src/convert_hf_to_gguf.py"
    o1 = subprocess.run([py, conv, f"{OUT}/merged", "--outtype", "f16", "--outfile", f"{OUT}/p9-F16.gguf"], capture_output=True, text=True)
    o2 = subprocess.run([py, conv, f"{OUT}/merged", "--mmproj", "--outtype", "f16", "--outfile", f"{OUT}/p9-mmproj-F16.gguf"], capture_output=True, text=True)
    q = subprocess.run([f"{R}/bin/llama-vulkan/llama-quantize.exe", f"{OUT}/p9-F16.gguf", f"{OUT}/p9-Q4_0.gguf", "Q4_0"], capture_output=True, text=True)
    import gguf as G
    names = [t.name for t in G.GGUFReader(f"{OUT}/p9-F16.gguf").tensors]
    mtpn = [n for n in names if "nextn" in n or "mtp" in n]
    assert o1.returncode == 0 and o2.returncode == 0, (o1.stderr[-800:], o2.stderr[-800:])
    return {"tensors": len(names), "mtp_tensors": len(mtpn), "mtp_names": mtpn[:8], "quant_rc": q.returncode}


@step("llama_load")
def llama_load():
    b = f"{R}/bin/llama-vulkan/llama-mtmd-cli.exe"
    img = f"{OUT}/probe.png"; toy_image(3).save(img)
    o = subprocess.run([b, "-m", f"{OUT}/p9-Q4_0.gguf", "--mmproj", f"{OUT}/p9-mmproj-F16.gguf", "--image", img, "-p", "What is on screen?",
                        "-n", "48", "--device", "Vulkan0", "-ngl", "99", "--temp", "0"], capture_output=True, text=True, timeout=600)
    s = subprocess.run([f"{R}/bin/llama-vulkan/llama-cli.exe", "-m", f"{OUT}/p9-Q4_0.gguf", "-p", "hi pip", "-n", "32", "-no-cnv",
                        "--device", "Vulkan0", "-ngl", "99", "--spec-type", "draft-mtp", "--spec-draft-n-max", "2"],
                       capture_output=True, text=True, timeout=600)
    assert o.returncode == 0, o.stderr[-800:]
    return {"vision_out": o.stdout[-500:], "mtp_rc": s.returncode, "mtp_tail": (s.stdout + s.stderr)[-900:]}


if __name__ == "__main__":
    load(); mask_check(); sft(); mtp(); merge(); gguf(); llama_load()
    RES["finished"] = time.strftime("%F %T"); save(); print("P9_DONE")
