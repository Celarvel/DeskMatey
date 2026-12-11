"""Language table for DeskMatey data (plan section 6): 201 languages, tier A/B, script, sample quota.

Qwen3.5's README states 201 languages and dialects but does not list them, so this table is our own
pick: Qwen3's published 119 plus the next largest written languages and the Arabic and Chinese varieties.
Writes data/languages.json.  Usage: python languages.py
"""
import json, math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "languages.json"

TIER_A = "en vi zh ja ko es pt fr de ru id th it nl pl tr ar hi bn uk ms tl cs sv ro el hu fa he ur".split()
CODESWITCH = ["vi", "zh", "ja", "es", "hi", "tl", "ms"]  # each mixed with en (plan section 6)

# code | name | ISO 15924 script | size: L >= 50M speakers, M 5-50M, S < 5M (rough)
_TABLE = """
en English Latn L|zh Chinese (Simplified) Hans L|zh-Hant Chinese (Traditional) Hant L|yue Cantonese Hant L|wuu Wu Chinese Hans M|nan Min Nan Hant M|hak Hakka Hant M
es Spanish Latn L|fr French Latn L|pt Portuguese Latn L|de German Latn L|it Italian Latn L|ru Russian Cyrl L|ja Japanese Jpan L|ko Korean Kore L|vi Vietnamese Latn L
th Thai Thai L|id Indonesian Latn L|ms Malay Latn M|tl Tagalog Latn M|nl Dutch Latn M|pl Polish Latn M|tr Turkish Latn L|ar Arabic (Standard) Arab L|hi Hindi Deva L
bn Bengali Beng L|uk Ukrainian Cyrl M|cs Czech Latn M|sv Swedish Latn M|ro Romanian Latn M|el Greek Grek M|hu Hungarian Latn M|fa Persian Arab L|he Hebrew Hebr M|ur Urdu Arab L
da Danish Latn M|nb Norwegian Bokmal Latn M|nn Norwegian Nynorsk Latn S|fi Finnish Latn M|et Estonian Latn S|lv Latvian Latn S|lt Lithuanian Latn S|sk Slovak Latn M
sl Slovenian Latn S|hr Croatian Latn M|sr Serbian Cyrl M|bs Bosnian Latn S|mk Macedonian Cyrl S|bg Bulgarian Cyrl M|sq Albanian Latn M|be Belarusian Cyrl M|lb Luxembourgish Latn S
ga Irish Latn S|gd Scottish Gaelic Latn S|cy Welsh Latn S|br Breton Latn S|mt Maltese Latn S|fy West Frisian Latn S|li Limburgish Latn S|is Icelandic Latn S|fo Faroese Latn S
ca Catalan Latn M|gl Galician Latn S|eu Basque Latn S|oc Occitan Latn S|ast Asturian Latn S|sc Sardinian Latn S|scn Sicilian Latn S|vec Venetian Latn S
lmo Lombard Latn S|lij Ligurian Latn S|fur Friulian Latn S|szl Silesian Latn S|hsb Upper Sorbian Latn S|la Latin Latn S|eo Esperanto Latn S
yi Yiddish Hebr S|hy Armenian Armn S|ka Georgian Geor S|az Azerbaijani Latn M|kk Kazakh Cyrl M|uz Uzbek Latn M|ky Kyrgyz Cyrl S|tk Turkmen Latn S|tt Tatar Cyrl S|ba Bashkir Cyrl S
cv Chuvash Cyrl S|sah Yakut Cyrl S|crh Crimean Tatar Latn S|ug Uyghur Arab M|tg Tajik Cyrl M|ps Pashto Arab M|prs Dari Arab M|ku Kurdish (Kurmanji) Latn M|ckb Central Kurdish Arab M
os Ossetian Cyrl S|ce Chechen Cyrl S|mn Mongolian Cyrl S|bo Tibetan Tibt S|dz Dzongkha Tibt S|ne Nepali Deva M|mr Marathi Deva L|gu Gujarati Gujr L|pa Punjabi Guru L|or Odia Orya M
as Assamese Beng M|mai Maithili Deva M|bho Bhojpuri Deva M|awa Awadhi Deva M|mag Magahi Deva M|hne Chhattisgarhi Deva M|sd Sindhi Arab M|si Sinhala Sinh M|sa Sanskrit Deva S
kok Konkani Deva S|doi Dogri Deva S|ks Kashmiri Arab S|sat Santali Olck S|mni Meitei Beng S|lus Mizo Latn S|ta Tamil Taml L|te Telugu Telu L|kn Kannada Knda M|ml Malayalam Mlym M
my Burmese Mymr M|shn Shan Mymr S|km Khmer Khmr M|lo Lao Laoo M|jv Javanese Latn L|su Sundanese Latn M|ceb Cebuano Latn M|ilo Ilocano Latn M|war Waray Latn S|hil Hiligaynon Latn S
bcl Bikol Latn S|pam Kapampangan Latn S|pag Pangasinan Latn S|min Minangkabau Latn M|ban Balinese Latn S|bjn Banjar Latn S|ace Acehnese Latn S|bug Buginese Latn S|mad Madurese Latn M
tet Tetum Latn S|mi Maori Latn S|sm Samoan Latn S|to Tongan Latn S|fj Fijian Latn S|haw Hawaiian Latn S|tpi Tok Pisin Latn S|mg Malagasy Latn M
arz Egyptian Arabic Arab L|apc Levantine Arabic Arab M|ars Najdi Arabic Arab M|ary Moroccan Arabic Arab M|acm Mesopotamian Arabic Arab M|aeb Tunisian Arabic Arab M|acq Ta'izzi-Adeni Arabic Arab M
am Amharic Ethi M|ti Tigrinya Ethi S|so Somali Latn M|om Oromo Latn M|ha Hausa Latn L|yo Yoruba Latn M|ig Igbo Latn M|ff Fula Latn M|wo Wolof Latn S|bm Bambara Latn S|ak Twi Latn M
ee Ewe Latn S|fon Fon Latn S|sw Swahili Latn L|rw Kinyarwanda Latn M|rn Kirundi Latn M|lg Luganda Latn S|luo Luo Latn S|ki Kikuyu Latn S|ln Lingala Latn S|kg Kikongo Latn S
zu Zulu Latn M|xh Xhosa Latn M|af Afrikaans Latn M|st Sesotho Latn S|tn Setswana Latn S|nso Northern Sotho Latn S|ts Tsonga Latn S|ss Swati Latn S|ve Venda Latn S|sn Shona Latn M
ny Chichewa Latn M|kab Kabyle Latn S|tzm Central Atlas Tamazight Tfng S|kea Kabuverdianu Latn S|ht Haitian Creole Latn M|pap Papiamento Latn S
qu Quechua Latn M|ay Aymara Latn S|gn Guarani Latn M|nah Nahuatl Latn S|quc K'iche' Latn S|yua Yucatec Maya Latn S
""".strip()

SCRIPTS = {"Latn": "Latin", "Hans": "Han (Simplified)", "Hant": "Han (Traditional)", "Cyrl": "Cyrillic", "Arab": "Arabic",
           "Deva": "Devanagari", "Beng": "Bengali", "Jpan": "Japanese", "Kore": "Hangul", "Thai": "Thai", "Grek": "Greek",
           "Hebr": "Hebrew", "Armn": "Armenian", "Geor": "Georgian", "Tibt": "Tibetan", "Gujr": "Gujarati", "Guru": "Gurmukhi",
           "Orya": "Odia", "Sinh": "Sinhala", "Olck": "Ol Chiki", "Taml": "Tamil", "Telu": "Telugu", "Knda": "Kannada",
           "Mlym": "Malayalam", "Mymr": "Myanmar", "Khmr": "Khmer", "Laoo": "Lao", "Ethi": "Ethiopic", "Tfng": "Tifinagh"}

# Sample quotas are post-filter targets (plan 6). Requests = quota * OVERGEN, since the judge drops some.
B_QUOTA = {"S": 150, "M": 150, "L": 200}
A_WEIGHT = {"L": 3.0, "M": 2.0}
A_EXTRA = {"en": 2.0}          # English gets double weight on top: most users and the teacher's best language
TOTAL_SAMPLES = 52000
OVERGEN = 1.15


def table():
    rows = []
    for chunk in _TABLE.split("\n"):
        for item in chunk.split("|"):
            parts = item.split()
            code, script, size, name = parts[0], parts[-2], parts[-1], " ".join(parts[1:-2])
            rows.append({"code": code, "name": name, "script": script, "script_name": SCRIPTS[script], "size": size})
    return rows


def build():
    rows = table()
    codes = [r["code"] for r in rows]
    assert len(codes) == len(set(codes)), "duplicate code"
    assert set(TIER_A) <= set(codes)
    for r in rows:
        r["tier"] = "A" if r["code"] in TIER_A else "B"
        r["codeswitch_with_en"] = r["code"] in CODESWITCH
        if r["tier"] == "B":
            r["quota"] = B_QUOTA[r["size"]]
    left = TOTAL_SAMPLES - sum(r["quota"] for r in rows if r["tier"] == "B")
    a = [r for r in rows if r["tier"] == "A"]
    w = {r["code"]: A_WEIGHT.get(r["size"], 1.5) * A_EXTRA.get(r["code"], 1.0) for r in a}
    for r in a:
        r["quota"] = int(left * w[r["code"]] / sum(w.values()))
    for r in rows:
        r["requests"] = math.ceil(r["quota"] * OVERGEN)
    return rows


def load():
    return json.loads(OUT.read_text(encoding="utf-8"))["languages"]


def main():
    rows = build()
    meta = {"source": "own table; Qwen3.5 README claims 201 languages without listing them",
            "count": len(rows), "tier_A": sum(r["tier"] == "A" for r in rows),
            "quota_total": sum(r["quota"] for r in rows), "requests_total": sum(r["requests"] for r in rows),
            "quota_tier_B": sum(r["quota"] for r in rows if r["tier"] == "B"), "overgen": OVERGEN}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"meta": meta, "languages": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
