# Spreadsheet Arena

Public release accompanying the Spreadsheet Arena paper.

> **Paper:** [arxiv.org/abs/2603.10002](https://arxiv.org/abs/2603.10002)

The dataset itself (`battles.csv`, `models.csv`, and the `outputs/` tree) is hosted on
Hugging Face at
[`Longitude-Labs/spreadsheet-arena-release`](https://huggingface.co/datasets/Longitude-Labs/spreadsheet-arena-release).


## Dataset contents

```
battles.csv           # one row per pairwise battle
models.csv            # per-model roster + appearance counts
outputs/<id>/
  sheet.json          # minified SheetSpec@2 document
  sheet.xlsx          # the Excel render voters actually saw
```

`<id>` is a 16-char hex identifier (HMAC-SHA256 of an internal UUID under a private
salt). Each `model_a_result_id` / `model_b_result_id` in `battles.csv` corresponds to
one `outputs/<id>/` directory.

## How to load

```python
from datasets import load_dataset

ds = load_dataset("Longitude-Labs/spreadsheet-arena-release", split="train")
ds[0]
# {'battle_id': '19b9c894e62b02e4', 'winner': 'a', 'prompt_text': '...',
#  'model_a_name': 'Claude Opus 4.1', 'model_a_result_id': '4c796bbe7de007e4', ...}

# Fetch the actual spreadsheet output for one side of a battle
from huggingface_hub import hf_hub_download

row = ds[0]
json_path = hf_hub_download(
    repo_id="Longitude-Labs/spreadsheet-arena-release",
    repo_type="dataset",
    filename=f"outputs/{row['model_a_result_id']}/sheet.json",
)
xlsx_path = hf_hub_download(
    repo_id="Longitude-Labs/spreadsheet-arena-release",
    repo_type="dataset",
    filename=f"outputs/{row['model_a_result_id']}/sheet.xlsx",
)
```

## Schema: `battles.csv`

| Column | Type | Description |
|---|---|---|
| `battle_id` | str (16 hex) | Stable hashed ID for this pairwise comparison |
| `arena_run_id` | str (16 hex) | Hashed ID of the arena run (tournament session) that produced this comparison |
| `winner` | enum | `a`, `b`, `tie`, or `both_bad` — the voter's choice |
| `prompt_id` | str (16 hex) | Hashed ID of the prompt being answered |
| `prompt_text` | str | The literal user prompt |
| `prompt_category` | str | Curated label: `Professional Finance`, `SMB & Personal`, `Corporate Finance & FP&A`, `Creative & Generative`, `Operations & Supply Chain`, `Academic & Research` |
| `model_a_name` | str | Display name of model A (e.g. `Claude Opus 4.5`) |
| `model_a_provider` | str | `anthropic`, `openai`, `google`, `xai`, `fireworks` |
| `model_a_api_model` | str | Exact API model ID (e.g. `claude-opus-4-5-20251101`) |
| `model_a_result_id` | str (16 hex) | Hashed ID; corresponds to `outputs/<id>/` |
| `model_a_execution_time_ms` | int | End-to-end generation latency for model A, in milliseconds |
| (same five `model_b_*` columns) | | |

## Schema: `models.csv`

| Column | Type | Description |
|---|---|---|
| `model_name` | str | Display name |
| `provider` | str | Inference provider |
| `api_model` | str | Exact API model ID |
| `n_battles` | int | Number of battles the model appears in (as A or B) |

## Schema: `outputs/<id>/sheet.json` — SheetSpec@2

Each file is a minified JSON document:

- `version`: always `"SheetSpec@2"`
- `sheets[]`: list of worksheets, each with:
  - `name`: sheet name
  - `cells[]`: per-cell records `{a1: "B5", type: "text"|"number"|"formula", value?: ..., formula?: ..., style?: {...}}`
  - `namedRanges[]?`: defined names
  - `conditionalFormats[]?`: per-sheet conditional formatting rules (color scales, data bars, cellIs, …)
- `outputs[]?`, `rules[]?`: optional metadata

The companion `sheet.xlsx` is the same content rendered to Excel via the same SpreadJS
code path the live arena uses to display spreadsheets to voters, so the file you
download is byte-equivalent to what the in-app "Download as Excel" button produces. Cell
styling, conditional formats, named ranges, and formulas are all preserved.

## Feature extraction — `features.py`

`features.py` computes structural features over a SheetSpec@2 document (`sheet.json`):
size (`num_cells`, `num_sheets`), formula usage (`pct_formula`, `formula_complexity`),
formatting (`pct_style`, `pct_fill`, `pct_bold`), and layout heuristics (`has_header`,
`has_summary`). `extract_features(sheet_json)` runs every extractor registered in the
`FEATURES` dict and returns a flat `{name: value}` mapping. To add a feature, define a
function and register it in `FEATURES` — it is picked up automatically.

```python
import json
from features import extract_features

sheet = json.load(open("outputs/4c796bbe7de007e4/sheet.json"))
extract_features(sheet)
# {'num_cells': 312, 'pct_formula': 0.41, 'formula_complexity': 7, 'has_summary': 1, ...}
```

## What the paper fits

For each battle we extract features from the two SheetSpec outputs and fit a single
logistic (Bradley-Terry) regression with **no intercept**:

$$\Pr(A \succ B) \;=\; \sigma\!\Big(\theta_A - \theta_B + \sum_f \beta_f \,(x_{f,A} - x_{f,B})\Big)$$

The skill columns ($\theta$) recover a model leaderboard; the feature columns ($\beta_f$)
recover the marginal effect of each spreadsheet feature on win probability, **after
controlling for model skill**. Filter `battles` by `prompt_category` before fitting to
compare how effects shift across task types.

## Setup

This project uses [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run python -c "from features import extract_features"
```

## Citation

```bibtex
@inproceedings{kundurthyna2026spreadsheetarena,
  title        = {SpreadsheetArena: Decomposing Preference in LLM Generation of Spreadsheet Workbooks},
  author       = {Kundurthy, Srivatsa and Na, Clara and Handley, Michael and Kirshner, Zach and Zhang, Chen Bo Calvin and Sharma, Manasi and Strubell, Emma and Ling, John},
  booktitle    = {Proceedings of the 43rd International Conference on Machine Learning},
  series       = {Proceedings of Machine Learning Research},
  publisher    = {PMLR},
  year         = {2026},
  eprint       = {2603.10002},
  archiveprefix = {arXiv},
  primaryclass = {cs.CL},
  url          = {https://arxiv.org/abs/2603.10002}
}
```

## License

[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). You may share and adapt
the data with attribution, but **not for commercial purposes**. For commercial licensing
inquiries, contact the dataset authors.
