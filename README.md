# swiss-vote

Reproducible prompting experiments. Claude models are called directly with the
official `anthropic` SDK; any other model goes through
[OpenRouter](https://openrouter.ai).
Each model call becomes one JSONL row that holds everything needed to reproduce
and analyze it.

## Concepts

- **Task** (`src/swiss_vote/tasks/`): a versioned, pure function from validated
  params to chat messages, plus a parser from answer text to a structured
  answer. Task + params fully define the prompt; any randomness (e.g. argument
  order) must come from a param such as `shuffle_seed`. Bump `version` when the
  template or parser changes.
- **Backends**: a model id without a slash (`claude-opus-5-5`) goes to the
  Anthropic API; one with a slash (`google/gemini-3.5-flash-lite`) goes to
  OpenRouter. Override with `backend = "..."`. The current Claude API (version
  `2026-10-21`) rejects `temperature`/`top_p`/`top_k`, so Claude models are
  controlled through `effort`; the config refuses unsupported settings instead
  of dropping them. `max_tokens` is required for Claude.
- **ModelConfig**: model id plus request params (`temperature`,
  `max_tokens`, `effort`, `reasoning`, `provider` routing, `json_mode`, free-form
  `extra`). Unset params are omitted, which leaves them at the provider default.
- **Experiment** (`experiments/*.toml`): task, fixed `params`, a `grid`
  (cartesian product), `model_defaults`, `[[models]]` and `replicates`.
- **Row** (`src/swiss_vote/records.py`): task, task_version, task_params,
  replicate, prompt messages, model, model_params (the exact request body minus
  messages), every model setting as its own column (temperature, top_p, max
  tokens, seed, effort, json_mode, web_search, tools, plugins, provider routing,
  data policy; null means not sent, provider default; web_search and tools are
  always explicit), status (`ok` / `parse_error` / `api_error`), parsed answer, raw
  answer text, reasoning text, finish_reason, the provider that served the call,
  OpenRouter generation id, usage and cost, raw response, timestamps, latency,
  and env (package version, git commit and whether the tree had uncommitted
  changes, Python, SDK).

Runs resume automatically: calls whose key (a hash of task, version, params,
request and replicate) already has a final row in the output file are skipped.
Rows with `api_error` are retried on the next run.

## Usage

```shell
uv sync
export ANTHROPIC_API_KEY=...      # Claude models
export OPENROUTER_API_KEY=...     # only if the experiment uses vendor/model ids
uv run swiss-vote tasks
uv run swiss-vote prompt demo_choice '{"question":"Q?","options":["a","b"],"shuffle_seed":1}'
uv run swiss-vote run experiments/demo.toml --dry-run
uv run swiss-vote run experiments/demo.toml            # -> results/demo.jsonl
uv run pytest
```

Load the results with `pandas.read_json("results/demo.jsonl", lines=True)`.
