# Does GPTScan Still Hold Up?

A replication of **GPTScan** with newer models: Y. Sun et al., *"GPTScan: Detecting Logic Vulnerabilities in Smart Contracts by Combining GPT with Program Analysis,"* ICSE 2024 ([arXiv:2308.03314](https://arxiv.org/abs/2308.03314), [code](https://github.com/GPTScan/GPTScan)).

**Project type:** replication with improvements. The improvement is swapping the 2023 `gpt-3.5-turbo` for newer low-cost models.

Course project by Shawn Lasrado, December 2026.

## Which experiments were reproduced

| Paper experiment | Status | Notes |
|---|---|---|
| Precision / recall on **Web3Bugs** | **Reproduced with newer models** | `gpt-3.5-turbo` is retired on the OpenAI API, so the GPT-3.5 baseline is the authors' published per-project result sheet. It was re-scored here, and matches the paper within 0.6 points. |
| Precision / recall on **DefiHacks** | Not reproduced | Its contract code must be fetched per contract from Etherscan/BscScan. There was no time to do this. |
| False positives removed by the static check | Partially reproduced | Measured from GPTScan's own metadata. Only single-file projects compiled, so 3 of the falcon-based checks were off for multi-file projects. |
| Time and cost per 1,000 lines | **Reproduced** | Measured from GPTScan's metadata and token counts. |
| Repeated runs per setup | Partly done | 2 runs per model instead of 3, because of the deadline. The runs agree within 2 points on every metric. |
| "Explain, then answer" prompt change | Not done | Planned. Needs a change to how GPTScan parses yes/no answers. |

## Results (Web3Bugs, 72 projects, 49 labelled bugs)

Scored per (project, bug type). Full output is in [`results/scores.txt`](results/scores.txt).

| Model | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| gpt-3.5-turbo (paper, per bug) | – | – | – | 57.14% | 83.33% | 67.80% |
| gpt-3.5-turbo (2023 sheet, this scorer) | 41 | 30 | 8 | 57.75% | 83.67% | 68.33% |
| gpt-4o-mini, run 1 | 23 | 49 | 26 | 31.94% | 46.94% | 38.02% |
| gpt-4o-mini, run 2 | 23 | 45 | 26 | 33.82% | 46.94% | 39.32% |
| gpt-4.1-mini, run 1 | 26 | 42 | 23 | 38.24% | 53.06% | 44.44% |
| gpt-4.1-mini, run 2 | 25 | 42 | 24 | 37.31% | 51.02% | 43.10% |

Between the two runs of each model, 87% (gpt-4o-mini) and 93% (gpt-4.1-mini) of reported (project, type) findings are identical.

Only one of the 72 projects compiled in these runs, and it has no labelled bugs. GPTScan's first-deposit check returns "no bug" when a project is not compiled. As a result, neither new model reported a first-deposit (FD) bug, while the 2023 run found 7 of 10. Leaving FD out of the scoring for all setups gives recall of 87.18% (2023), 58.97% (gpt-4o-mini) and 66.67% (gpt-4.1-mini).

Both newer models score below the 2023 run on precision and on recall. 37 (gpt-4o-mini) and 27 (gpt-4.1-mini) reported bug types were never flagged in 2023. They are counted as false positives here and are listed under `NEEDS_TRIAGE` in `results/scores.txt`.

| Model | Static check: candidates before → after | Seconds / kLOC | Tokens / kLOC | Cost, full run | $ / kLOC |
|---|---|---|---|---|---|
| gpt-3.5-turbo (paper) | – | 14.39 | – | – | 0.01 |
| gpt-4o-mini | 1,152 → 399 (65% removed) | 25.3 | 8,598 | $0.53 | 0.0014 |
| gpt-4.1-mini | 1,135 → 658 (42% removed) | 26.2 | 8,826 | $1.43 | 0.0038 |

Time is GPTScan's own per-project clock, including API waits, with 5 projects in parallel. Cost is the token counts × OpenAI list price ($0.15/$0.60 and $0.40/$1.60 per 1M input/output tokens). Tokens are counted with GPTScan's GPT-3.5 tokenizer, so they are approximate. Per-project results for all three are in [`results/project_results.csv`](results/project_results.csv).

## Repository layout

```
setup.sh                 one-time setup: GPTScan + patch, venv, datasets
patches/gptscan.patch    all changes to GPTScan's source (see below)
patches/windows/sha3.py  stand-in for pysha3, which does not build on Windows
scripts/run_batch.py     run GPTScan over all Web3Bugs projects for one model
scripts/score_run.py     score runs against the authors' labels
scripts/list_projects.py list the 72 labelled project ids
runs/<model>/run{1,2}/   raw results: per-project JSON, metadata, logs, summary.jsonl
results/                 scores and the report
```

## How to reproduce

Tested on Windows 11 with Git Bash. Linux should work too, but it is untested with this version.

Prerequisites: `git`, [`uv`](https://docs.astral.sh/uv/), Java 17+, Python 3 (any version, for the scripts), `curl`, and an OpenAI API key with a few dollars of credit.

```bash
bash setup.sh                                   # ~10 min, ~1 GB
echo "sk-..." > openai_key.txt                  # git-ignored; never commit it

# check the harness without spending money (every LLM call fails at once)
python scripts/run_batch.py --dry-run --workers 6

# real runs (~30 min each with 5 workers; well under $1 each)
python scripts/run_batch.py --model gpt-4o-mini  --run 1 --workers 5
python scripts/run_batch.py --model gpt-4.1-mini --run 1 --workers 5

# score
python scripts/score_run.py runs/gpt-4o-mini/run* runs/gpt-4.1-mini/run*
```

A project whose run had any failed LLM call is marked `llm_failures` in `summary.jsonl` and left out of scoring. To rerun such a project, pass its id, e.g. `python scripts/run_batch.py --model gpt-4o-mini --run 1 23`. The newest line for a project wins.

## How results are scored

The authors' label sheet (`GPTScan-Web3Bugs/web3bugs_res_temp0_230723.csv`) gives, per project, the bug **types** their 2023 run got right (TP), wrong (FP) and missed (FN). It does not give code locations. So:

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

## Deviations from the paper and known limitations

- **No multi-file builds.** GPTScan compiles single-file projects itself. Multi-file (Hardhat/Truffle/Foundry) projects need their npm dependencies installed and built first. Without that, falcon is not initialised, and 3 static checks (`find_data_dependency`, `first_deposit_check`, `is_arg_taint`) answer "no bug". This is upstream's own behaviour on a compile failure, and it can lower recall. An earlier Linux attempt built 55 of 72 projects, but it needed many per-project fixes and could not be carried over in time.
- **Baseline is not a fresh run**: see above.
- **Two runs per model**, not three. The runs agree within 2 points on every metric.
- **Type-level scoring** counts a correct bug type in the wrong function as a hit.
- GPTScan skips any path containing `external`, `openzeppelin`, `uniswap`, etc. by design (upstream README). The paper's runs had the same blind spot.
- Single-file projects with a caret pragma (`^0.8.0`) compile with the newest patch version of that minor line.

## License

GPTScan is AGPL-3.0. This repository holds a patch to it, not a copy, plus original scripts. The patch is distributed under the same license.
