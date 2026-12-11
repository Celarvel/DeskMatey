"""Replay row (plan 7.2, 5%): sample ~3k rows of CohereLabs/aya_dataset (Apache-2.0) spread over its languages.

Raw parquet: J:/Agent/cache/deskmatey/aya_dataset/ (download command in Scripts.md). Output:
J:/Agent/projects/deskmatey-data/replay/replay.jsonl, chat-format rows with no tools and no persona.
Usage: python replay.py [--n 3000]
"""
import argparse, json, random
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

RAW = Path("J:/Agent/cache/deskmatey/aya_dataset/train-00000-of-00001.parquet")
OUT = Path("J:/Agent/projects/deskmatey-data/replay/replay.jsonl")
# aya ISO 639-3 codes -> languages.json codes, where they differ
MAP = {"amh": "am", "arb": "ar", "ben": "bn", "dan": "da", "deu": "de", "ell": "el", "eng": "en", "eus": "eu", "fil": "tl", "fin": "fi",
       "fra": "fr", "gle": "ga", "guj": "gu", "hat": "ht", "hau": "ha", "hin": "hi", "hun": "hu", "ibo": "ig", "ind": "id", "ita": "it",
       "jav": "jv", "jpn": "ja", "kan": "kn", "kir": "ky", "kor": "ko", "kur": "ku", "lit": "lt", "mal": "ml", "mar": "mr", "mlg": "mg",
       "msa": "ms", "zsm": "ms", "mya": "my", "nep": "ne", "npi": "ne", "nld": "nl", "nya": "ny", "pan": "pa", "pes": "fa", "pol": "pl", "por": "pt",
       "pus": "ps", "pbt": "ps", "rus": "ru", "sin": "si", "sna": "sn", "snd": "sd", "som": "so", "spa": "es", "sqi": "sq", "als": "sq", "srp": "sr",
       "sun": "su", "swa": "sw", "swh": "sw", "swe": "sv", "tam": "ta", "tel": "te", "tha": "th", "tur": "tr", "ukr": "uk", "urd": "ur",
       "vie": "vi", "wol": "wo", "xho": "xh", "yor": "yo", "zho": "zh", "zul": "zu", "ceb": "ceb", "nso": "nso", "ary": "ary", "ars": "ars",
       "acq": "acq", "arz": "arz", "apc": "apc", "ajp": "apc", "tgl": "tl", "kin": "rw", "lug": "lg", "sot": "st", "tsn": "tn", "ory": "or",
       "asm": "as", "bul": "bg", "ces": "cs", "hrv": "hr", "heb": "he", "kaz": "kk", "ron": "ro", "slk": "sk", "slv": "sl", "tat": "tt",
       "uzn": "uz", "khm": "km", "lao": "lo", "mri": "mi", "smo": "sm", "fij": "fj", "mkd": "mk", "bel": "be", "hye": "hy", "kat": "ka",
       "azj": "az", "aze": "az", "mlt": "mt", "cym": "cy", "glg": "gl", "cat": "ca", "isl": "is", "nor": "nb", "nob": "nb", "est": "et",
       "lav": "lv", "ltz": "lb", "bos": "bs", "tgk": "tg", "tuk": "tk", "uig": "ug", "mon": "mn", "khk": "mn", "bod": "bo", "zho_Hant": "zh-Hant", "ckb": "ckb", "plt": "mg"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=5050)
    args = ap.parse_args()
    t = pq.read_table(RAW, columns=["inputs", "targets", "language", "language_code", "annotation_type"]).to_pylist()
    by = defaultdict(list)
    for r in t:
        if 10 <= len(r["inputs"]) <= 1500 and 5 <= len(r["targets"]) <= 2000:
            by[r["language_code"]].append(r)
    rng = random.Random(args.seed)
    # equal share per language, leftover goes to languages with more rows
    quota, left, langs = {}, args.n, sorted(by, key=lambda k: len(by[k]))
    for i, k in enumerate(langs):
        q = min(len(by[k]), left // (len(langs) - i))
        quota[k] = q; left -= q
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cnt = Counter()
    with open(OUT, "w", encoding="utf-8") as f:
        for k in sorted(quota):
            for j, r in enumerate(rng.sample(by[k], quota[k])):
                f.write(json.dumps({"id": f"replay-{k}-{j:04d}", "kind": "replay", "lang": MAP.get(k, k), "aya_code": k,
                                    "language": r["language"], "annotation_type": r["annotation_type"], "source": "CohereLabs/aya_dataset",
                                    "messages": [{"role": "user", "content": r["inputs"]}, {"role": "assistant", "content": r["targets"]}]},
                                   ensure_ascii=False) + "\n")
                cnt[k] += 1
    print(json.dumps({"rows": sum(cnt.values()), "languages": len(cnt), "min": min(cnt.values()), "max": max(cnt.values()),
                      "unmapped": sorted(k for k in cnt if k not in MAP)}))


if __name__ == "__main__":
    main()
