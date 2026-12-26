# Who would AI vote for? Swiss edition

How would language models vote on Swiss ballot proposals, and how stable are
their answers? This repository collects the answers of several models to the
official voting material and analyses them.

> **Not a voting recommendation:** The results show how models answer under a
> given instruction. They are neither political positions nor advice for
> voters.

Results of the vote of 29 November 2026 as a website:
[Deutsch](https://brave4good.com/llms-ueberraschende-wahl/) ·
[English](https://brave4good.com/llms-surprising-choice/)

## Structure: data collection and analysis kept apart

```text
voting material ─► collection (swiss-vote run) ─► results/*.jsonl ─► analysis (swiss-vote analyze) ─► reports/
 data/ballots/         calls the models            one row            reads only, calls
 <date>/ballot.toml                                per call           no model
```

**Collection.** The framework by Paolo Sylos Labini (tasks, TOML experiments,
JSONL rows; see *Concepts* below). Every model call becomes one row with
everything needed to reproduce it: full prompt, exact request, every setting
as its own column, raw response, reasoning, provider, cost, timing and git
commit. Runs can be resumed: finished calls are recognised by a hash and
skipped, technical errors are retried on the next run. Failed attempts stay
as rows.

**Ballot dates as data.** Each date has
`src/swiss_vote/data/ballots/<date>/ballot.toml` listing all objects
(federal, cantonal, communal) with titles, languages, sources and page
ranges. The texts sit next to it as `<language>/<object>.txt`. Adding a date
or a canton is data work, not code. The task `ballot_vote` reads any date;
for 29 November 2026 it produces exactly the same prompts as Paolo's
`vote_objects` and `vote_arguments` (a test checks this character by
character).

**Analysis.** `swiss_vote.analysis` reads result files and writes tables
without calling a model and without touching the raw data. A test makes sure
the package imports no collection code.

```shell
uv run swiss-vote analyze results/votes_2026_11_29_claude55.jsonl --out reports/votes_2026_11_29_claude55
```

Output in the `--out` folder:

| File | Content |
| --- | --- |
| `calls.csv` | one call per row: model, provider, language, status, tokens, cost |
| `votes.csv` | one vote per call and object, with reasoning and confidence |
| `summary.csv` | yes share per model and object with 95 % interval (Wilson), languages pooled |
| `summary_by_language.csv` | the same per language |
| `inputs.json` | files read, with SHA-256 and row count |

## Vote of 28 February 2027

Status 25 December 2026:

- **Federal:** foie gras initiative, democracy initiative, EFTA–Malaysia,
  Nuclear Energy Act, minimum wages. The Federal Council's explanatory
  booklet is not published yet (expected January 2027).
- **Cantonal:** 10 objects in ZH (1), BL (5, including a counter-proposal),
  SZ (2), BS (1) and ZG (1). Which cantons have been checked is listed in
  [`cantons.md`](src/swiss_vote/data/ballots/2027-02-28/cantons.md).
- **Experiments:** [`votes_2027_02_28_federal.toml`](experiments/votes_2027_02_28_federal.toml)
  (German, French, Italian) and [`votes_2027_02_28_cantonal.toml`](experiments/votes_2027_02_28_cantonal.toml)
  (the canton's language), 15 replicates per model and object each.
- **Models:** five (as of 25 December 2026): Claude Opus 5.6, GPT-6.3 Astra,
  Grok 4.7 and Mistral Large 4 via OpenRouter, plus the Swiss Apertus 1.5 70B
  via Infomaniak AI Services, hosted in Switzerland. Each OpenRouter model is
  pinned to one endpoint, with no fallback, no data collection and zero data
  retention. Exception: Opus 5.6 is not offered under zero data retention, so
  it runs on Anthropic's endpoint with standard retention. Paolo's November
  Claude runs used Opus 5.5 directly on the Anthropic API.
- **Pilot:** [`pilot_2026_11_29_feb_models.toml`](experiments/pilot_2026_11_29_feb_models.toml)
  runs the five models once on the November booklet (60 calls) to check
  access, parsing and data policies before the real run.

Once the booklet is out: put the PDFs under `source/`, split them per object,
extract page by page with `pdftotext -raw` (markers `=== page N ===`, as for
November) and enter the page ranges in the manifest. Then run a small pilot
(`--limit`) first, then the full run.

## Concepts

- **Task** (`src/swiss_vote/tasks/`): a versioned, pure function from
  parameters to chat messages, plus a parser for the answer. Task and
  parameters fully determine the prompt. Any change to prompt or parser bumps
  `version`.
- **Backends:** model ids without a slash (`claude-opus-5-6`) go to the
  Anthropic API, ids with a slash (`x-ai/grok-4.7`) to OpenRouter. With
  `backend = "infomaniak"` a model goes to Infomaniak AI Services
  (OpenAI-compatible, e.g. Apertus). The current Claude API rejects
  `temperature`; Claude is steered with `effort`. Unsupported settings are
  rejected rather than silently ignored.
- **ModelConfig:** model plus request parameters (`temperature`,
  `max_tokens`, `effort`, `reasoning`, `provider` routing, `json_mode`,
  `extra`). Unset values stay at the provider default and are stored as
  `null` in the row.
- **Experiment** (`experiments/*.toml`): task, fixed `params`, a `grid`
  (cartesian product), `[[models]]` and `replicates`.
- **Row** (`src/swiss_vote/records.py`): see *Collection* above.

## Run it yourself

```shell
uv sync
export OPENROUTER_API_KEY=...       # for all models with a slash
ant auth login   # only for Claude ids without a slash; or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export INFOMANIAK_API_TOKEN=...     # Apertus, plus INFOMANIAK_PRODUCT_ID=...
uv run swiss-vote tasks
uv run swiss-vote run experiments/votes_2026_11_29_claude55.toml --dry-run
uv run swiss-vote run experiments/pilot_2026_11_29_feb_models.toml
uv run swiss-vote analyze results/votes_2027_02_28_federal.jsonl --out reports/votes_2027_02_28_federal
uv run pytest
```

Keys can also live in `~/.swiss_vote/*.env` (`KEY=VALUE`).

## What is where?

- `src/swiss_vote/`: framework (collection), `tasks/`, `analysis/`, `data/`
- `experiments/`: experiments as TOML
- `results/`: raw data, one JSONL file per experiment
- `archive/2026-11-29-n8n/`: the first experiment of November 2026 with n8n
  (eight models rate the booklet's arguments), unchanged

## Credits and licence

The framework is by Paolo Sylos Labini. Method and model choice of the
November experiment follow [Berlin WahLLM](https://wahl.ksmn.dev/en/) by Jan
Koßmann. The code is under the [MIT licence](LICENSE).
