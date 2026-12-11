# Dataset sources

Every source used for training or eval, with its licence, goes here before first use. Research-only licences are eval only.

| Source | Use | Licence | Link |
|---|---|---|---|
| CohereLabs/aya_dataset (train split, revision f9ea045) | replay row (plan 7.2, 5%): ~3k human-written prompt/answer pairs spread over its 65 languages | Apache-2.0 (dataset card) | https://huggingface.co/datasets/CohereLabs/aya_dataset |
| Rendered screens (own HTML templates, `render_screens.py`) | screen understanding (plan 7.3): synthetic screens of all taxonomy rows with known OCR text; invented app names, own code snippets and text, procedural canvas art, no copied branding | own | `J:\Agent\projects\deskmatey-data\screens\rendered\` |
| GUI-360 test images (vyokky/GUI-360, `test/image.tar.gz`) | screen understanding: real Word, Excel, PowerPoint screens; 7,500 sampled, 8% test by task id | MIT (dataset card) | https://huggingface.co/datasets/vyokky/GUI-360 |
| AgentNet images (xlangai/AgentNet), the 1,498 already on J: from BetterRecall's eval | eval only for DeskMatey screens (they are BetterRecall's held-out set) | MIT | https://huggingface.co/datasets/xlangai/AgentNet |
| wikitext-2-raw-v1 test (Salesforce/wikitext) | pre-flight P6/P8 perplexity and KL text only | CC BY-SA 3.0 | https://huggingface.co/datasets/Salesforce/wikitext |
| Tatoeba sentences (cmn, jpn, kor, rus), already in `J:\Agent\cache\tatoeba\` | pre-flight P8 multilingual KL text only | CC BY 2.0 FR | https://tatoeba.org/downloads |
