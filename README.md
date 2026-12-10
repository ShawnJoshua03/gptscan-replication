# Does GPTScan Still Hold Up?

A replication of **GPTScan** with newer models: Y. Sun et al., *"GPTScan: Detecting Logic Vulnerabilities in Smart Contracts by Combining GPT with Program Analysis,"* ICSE 2024 ([arXiv:2308.03314](https://arxiv.org/abs/2308.03314), [code](https://github.com/GPTScan/GPTScan)).

**Project type:** replication with improvements: newer low-cost models in place of the retired `gpt-3.5-turbo`, and an explain-then-answer prompt.

Course project by Shawn Lasrado, December 2026.

**Video:** [15-minute presentation](https://youtu.be/ZybXAn20j34) · **Slides:** [results/slides.pdf](results/slides.pdf) · **Report:** [results/report.pdf](results/report.pdf) (3 pages) · **Paper:** [arXiv:2308.03314](https://arxiv.org/abs/2308.03314) ([PDF](https://arxiv.org/pdf/2308.03314)) · **Original code:** [GPTScan/GPTScan](https://github.com/GPTScan/GPTScan)

## Why an exact replication is no longer possible

GPTScan was built and tuned for `gpt-3.5-turbo`. OpenAI has since retired that model, so the paper's configuration can no longer be run by anyone. Most design choices in this project follow from that:

- **Baseline.** The authors' published per-project result sheet is the only GPT-3.5 run that still exists, so it is the baseline.
- **Dataset.** That sheet covers Web3Bugs, so Web3Bugs is the dataset where a like-for-like comparison is possible.
- **Scoring.** The sheet lists bug *types* per project, not code locations, so results are scored per (project, type). The scorer is checked by scoring the sheet itself: it lands within 0.6 points of the paper.
- **Models.** The question becomes whether GPTScan holds up with the models that replaced GPT-3.5 at a similar price: `gpt-4o-mini` and `gpt-4.1-mini`.
- **Prompt.** GPTScan's prompts and yes/no parsing were written for GPT-3.5. The explain-then-answer option tests whether a prompt suited to newer models recovers what was lost.
- **Repeated runs.** With no original run to repeat, the new models are run three times each, so a real gap can be told apart from run-to-run noise.

## Which experiments were reproduced

| Paper experiment | Status | Notes |
|---|---|---|
| Precision / recall on **Web3Bugs** | **Reproduced with newer models** | `gpt-3.5-turbo` is retired (see above), so the GPT-3.5 baseline is the authors' published per-project result sheet. It was re-scored here, and matches the paper within 0.6 points. |
| False positives removed by the static check | Partially reproduced | Measured from GPTScan's own metadata. Only one project compiled, so 3 of the falcon-based checks were off for the other 71. |
| Time and cost per 1,000 lines | **Reproduced** | Measured from GPTScan's metadata and token counts. |
| Repeated runs per setup | **Done** | 3 full runs per model. Standard deviation is at most 1.23 points on every metric. |
| "Explain, then answer" prompt change | **Done (improvement)** | One full run per model with `--prompt explain`. Recall +8 to +9 points, precision level. |

## Results (Web3Bugs, 72 projects, 49 labelled bugs)

Scored per (project, bug type). Full output is in [`results/scores.txt`](results/scores.txt).

| Model | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| gpt-3.5-turbo (paper, per bug) | – | – | – | 57.14% | 83.33% | 67.80% |
| gpt-3.5-turbo (2023 sheet, this scorer) | 41 | 30 | 8 | 57.75% | 83.67% | 68.33% |
| gpt-4o-mini, run 1 | 23 | 49 | 26 | 31.94% | 46.94% | 38.02% |
| gpt-4o-mini, run 2 | 23 | 45 | 26 | 33.82% | 46.94% | 39.32% |
| gpt-4o-mini, run 3 | 23 | 50 | 26 | 31.51% | 46.94% | 37.70% |
| **gpt-4o-mini, mean ± sd** | | | | **32.42 ± 1.23%** | **46.94 ± 0.00%** | **38.35 ± 0.85%** |
| gpt-4.1-mini, run 1 | 26 | 42 | 23 | 38.24% | 53.06% | 44.44% |
| gpt-4.1-mini, run 2 | 25 | 42 | 24 | 37.31% | 51.02% | 43.10% |
| gpt-4.1-mini, run 3 | 26 | 42 | 23 | 38.24% | 53.06% | 44.44% |
| **gpt-4.1-mini, mean ± sd** | | | | **37.93 ± 0.53%** | **52.38 ± 1.18%** | **44.00 ± 0.77%** |
| gpt-4o-mini, explain-then-answer | 27 | 55 | 22 | 32.93% | 55.10% | 41.22% |
| gpt-4.1-mini, explain-then-answer | 30 | 47 | 19 | 38.96% | 61.22% | 47.62% |

Any two runs of the same model share 87–88% (gpt-4o-mini) and 90–94% (gpt-4.1-mini) of their reported (project, type) findings.

**Explain, then answer.** GPTScan's property question asks for a bare "Yes" or "No". With `--prompt explain` the model first explains its reasoning in up to three sentences and ends with "Answer: Yes" or "Answer: No"; the parser reads that last line. Recall rose by 8 to 9 points for both models, far beyond the run-to-run noise, while precision stayed level. F1 rose by 2.9 (gpt-4o-mini) and 3.6 (gpt-4.1-mini) points. Cost rose by 20–23%. This is one run per model.

Only one of the 72 projects compiled in these runs, and it has no labelled bugs. GPTScan's first-deposit check returns "no bug" when a project is not compiled. As a result, neither new model reported a first-deposit (FD) bug, while the 2023 run found 7 of 10. Leaving FD out of the scoring for all setups gives recall of 87.18% (2023), 58.97% (gpt-4o-mini) and 66.67% (gpt-4.1-mini).

Both newer models score below the 2023 run on precision and on recall. In run 1, 37 (gpt-4o-mini) and 27 (gpt-4.1-mini) reported bug types were never flagged in 2023. They are counted as false positives here and are listed under `NEEDS_TRIAGE` in `results/scores.txt`.

| Model | Static check: candidates before → after | Seconds / kLOC | Tokens / kLOC | Cost, full run | $ / kLOC |
|---|---|---|---|---|---|
| gpt-3.5-turbo (paper) | – | 14.39 | – | – | 0.01 |
| gpt-4o-mini | 1,152 → 399 (65% removed) | 25.3 | 8,598 | $0.53 | 0.0014 |
| gpt-4.1-mini | 1,135 → 658 (42% removed) | 26.2 | 8,826 | $1.43 | 0.0038 |
| gpt-4o-mini, explain | 1,232 → 422 (66% removed) | 24.5 | 9,282 | $0.65 | 0.0017 |
| gpt-4.1-mini, explain | 1,181 → 680 (42% removed) | 23.1 | 9,442 | $1.71 | 0.0045 |

Time is GPTScan's own per-project clock, including API waits, with 5 projects in parallel. Cost is the token counts × OpenAI list price ($0.15/$0.60 and $0.40/$1.60 per 1M input/output tokens). Tokens are counted with GPTScan's GPT-3.5 tokenizer, so they are approximate. Per-project results (2023 sheet and run 1 of each model) are in [`results/project_results.csv`](results/project_results.csv). Default-prompt rows in this table are run 1.

## Repository layout

```
setup.sh                 one-time setup: GPTScan + patch, venv, datasets
patches/gptscan.patch    all changes to GPTScan's source (see below)
patches/windows/sha3.py  stand-in for pysha3, which does not build on Windows
scripts/run_batch.py     run GPTScan over all Web3Bugs projects for one model
scripts/score_run.py     score runs against the authors' labels
scripts/list_projects.py list the 72 labelled project ids
data/                    the authors' label sheet (see "How results are scored")
runs/<model>/run{1,2,3}/ raw results: per-project JSON, metadata, logs, summary.jsonl
results/                 scores, report and slides
```

## How to reproduce

Tested on Windows 11 with Git Bash. The scripts also handle Linux and macOS paths, but the reported runs were made on Windows.

**To check the reported numbers only** (no setup, no key, no cost), score the committed runs with any Python 3:

```bash
python scripts/score_run.py runs/gpt-4o-mini/run* runs/gpt-4.1-mini/run* runs/*-explain/run*
```

**To rerun everything:**

**An OpenAI API key is required for real runs.** Each full 72-project run costs about $0.50–$1.70 at OpenAI list prices. Scoring the committed results and `--dry-run` need no key.

Prerequisites: `git`, [`uv`](https://docs.astral.sh/uv/), Java 17+, Python 3 (any version, for the scripts), `curl`, and your own OpenAI API key with a few dollars of credit.

```bash
bash setup.sh                                   # ~10 min, ~1 GB
echo "sk-..." > openai_key.txt                  # git-ignored; never commit it

# check the harness without spending money (every LLM call fails at once)
python scripts/run_batch.py --dry-run --workers 6

# real runs (~30–40 min each with 5 workers; $0.50–$1.70 each)
python scripts/run_batch.py --model gpt-4o-mini  --run 1 --workers 5
python scripts/run_batch.py --model gpt-4.1-mini --run 1 --workers 5
# repeat with --run 2 and --run 3

# explain-then-answer prompt (results go to runs/<model>-explain/)
python scripts/run_batch.py --model gpt-4.1-mini --prompt explain --run 1 --workers 5

# score
python scripts/score_run.py runs/gpt-4o-mini/run* runs/gpt-4.1-mini/run* runs/*-explain/run*
```

A project whose run had any failed LLM call is marked `llm_failures` in `summary.jsonl` and left out of scoring. To rerun such a project, pass its id, e.g. `python scripts/run_batch.py --model gpt-4o-mini --run 1 23`. The newest line for a project wins.

## How results are scored

The authors' label sheet (`data/web3bugs_res_temp0_230723.csv`, copied unchanged from [MetaTrustLabs/GPTScan-Web3Bugs](https://github.com/MetaTrustLabs/GPTScan-Web3Bugs)) gives, per project, the bug **types** their 2023 run got right (TP), wrong (FP) and missed (FN). It does not give code locations. So:

- **truth(p)** = TP-type ∪ FN-type codes for project *p*. This includes the "(new)" bugs the paper counted as real.
- **prediction(p)** = the rule codes GPTScan reported for *p*.
- TP, FP and FN are counted per (project, type).

A predicted type that is not in truth(p), and was not a 2023 false positive either, is listed as `NEEDS_TRIAGE`. It may be a real bug that neither the dataset nor the 2023 run found. It counts as a false positive unless checked by hand.

## Changes to GPTScan (`patches/gptscan.patch`)

1. **Model as a setting.** Set with `GPTSCAN_MODEL`, default `gpt-3.5-turbo`.
2. **Failed LLM calls are logged.** Upstream catches timeouts and API errors and carries on as if the answer were "no bug". The run still succeeds, and recall silently drops. Every failure now goes to `GPTSCAN_FAILLOG`.
3. **`GPTSCAN_DRYRUN=1`**: every LLM call fails at once, so the harness can be tested for free.
4. **Threads instead of a new process per question.** On Windows each `multiprocessing.Pool` starts a new interpreter (~4 s per GPT question). One project went from 501 s to 15 s.
5. **Windows compile fix.** crytic-compile drops the drive letter from absolute solc paths (`Unknown file: Users:\...`), so GPTScan compiles from inside the project with a relative path.
6. **`GPTSCAN_PRECOMPILED=1`**: reuse artifacts of an already-built Hardhat project. Not used in the reported runs.
7. **`GPTSCAN_PROMPT=explain`**: the property question asks for a short explanation before the yes/no, and the parser reads the final `Answer:` line. Off by default.

## Deviations from the paper and known limitations

- **No multi-file builds.** GPTScan compiles single-file projects itself. Multi-file (Hardhat/Truffle/Foundry) projects need their npm dependencies installed and built first. Without that, falcon is not initialised, and 3 static checks (`find_data_dependency`, `first_deposit_check`, `is_arg_taint`) answer "no bug". This is upstream's own behaviour on a compile failure, and it can lower recall.
- **Baseline is not a fresh run**: see above.
- **Model versions can change.** `gpt-4o-mini` and `gpt-4.1-mini` are aliases that OpenAI can repoint to a newer snapshot or retire. The reported runs were made in December 2026. Even at temperature 0 the API is not fully deterministic, which is why each model was run three times.
- **Explain-then-answer has one run per model.** Its recall gain is far larger than the run-to-run spread of the default prompt, but it was not repeated.
- **`NEEDS_TRIAGE` findings were not checked by hand.** They count as false positives, so precision for the new models may be understated.
- **Type-level scoring** counts a correct bug type in the wrong function as a hit.
- GPTScan skips any path containing `external`, `openzeppelin`, `uniswap`, etc. by design (upstream README). The paper's runs had the same blind spot.
- Single-file projects with a caret pragma (`^0.8.0`) compile with the newest patch version of that minor line.

## License

GPTScan is AGPL-3.0. This repository holds a patch to it, not a copy, plus original scripts. The patch is distributed under the same license. The label sheet in `data/` is the GPTScan authors' published result file, included unchanged for scoring; all credit for it belongs to them.

This is a research replication, not a security audit tool. A clean GPTScan result does not mean a contract is safe.
