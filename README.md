# SkillStack

SkillStack runs the same tasks against a model with no skills, each skill alone, and pairs of skills. It grades the answers locally and shows which combinations gain or lose accuracy. Each model gets its own comparison.

![Measured compatibility matrix for four Python review skills on Qwen2.5-Coder](https://raw.githubusercontent.com/timeqx/skillstack/v0.2.1/docs/review-matrix.png)

In 264 local observations, data-flow and privacy review together recovered to baseline after both lost accuracy individually. The cells show the interaction effect in percentage points. On 18 fresh tasks, the interaction was +8.3 points on a 1.5B model and −13.9 on a 4B model. Both intervals included zero. [Original study and report](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/review/README.md) · [Two-model holdout](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/holdout/README.md)

## Try it

Install from PyPI with Python 3.12 or newer.

```sh
python -m pip install skillstacklab==0.2.1
skillstack demo
```

To install the wheel from the GitHub release, run

```sh
python -m pip install https://github.com/timeqx/skillstack/releases/download/v0.2.1/skillstacklab-0.2.1-py3-none-any.whl
skillstack demo
```

From this checkout, with Python 3.12 or newer:

```sh
python -m pip install .
skillstacklab demo
```

The demo includes two formatting skills and ten tasks. It makes 40 calls to a deterministic fixture responder and saves a standalone HTML report. Both `skillstack` and `skillstacklab` invoke the CLI. To run directly from source with uv, use `uv run skillstacklab demo`.

```sh
skillstacklab init --directory my-bench
cd my-bench
skillstacklab doctor
skillstacklab validate
skillstacklab run --skill skills/json-envelope --suite benchmarks/skill-interference.yaml
skillstacklab compare --skill skills/json-envelope --skill skills/uppercase-reply
skillstacklab matrix --skills skills --max-combination 2 --repeat 3 --dry-run
skillstacklab matrix --repeat 3 --max-cost 1.00
skillstacklab matrix --both-orders
skillstacklab ablate --skill skills/json-envelope --skill skills/uppercase-reply
skillstacklab discover --agent codex
skillstacklab history
skillstacklab report --format html
skillstacklab report --format json
skillstacklab diff RUN_ID_BEFORE RUN_ID_AFTER
skillstacklab diff RUN_ID_BEFORE RUN_ID_AFTER --max-drop-pp 5
```

`init` copies editable starter files. Paths supplied on the command line are relative to the working directory. Default suite and skill paths are relative to the chosen configuration. Without a project configuration the CLI uses its bundled offline examples. An empty project skill directory allows a baseline-only run.

## Providers and limits

**Cloud runs send task prompts, base system instructions and selected skill bodies to the provider. Spending limits use configured prices. Your provider determines the bill.** Local and offline experiments keep these inputs on your machine.

Edit the `models` list in `skillstack.yaml`. Providers include `mock`, `local`, `openai` (Chat Completions), `anthropic` (Messages), `gemini` (Google generateContent) and `opencode-go` (Chat Completions or Gemini's generateContent format). For OpenCode Go select a model that supports one of those formats. Cloud entries require a model ID available to your account and positive input and output prices in USD per million tokens. Use prices covering the highest applicable rate for your request class. Credentials come from `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `OPENCODE_GO_API_KEY` respectively. Local requests use the configured loopback port.

```yaml
models:
  - provider: local
    model: my-local-model
    local_port: 8080
repeat: 3
seed: 42
concurrency: 2
max_calls: 200
max_cost: 0.50
max_input_tokens: 4096
max_output_tokens: 256
retries: 1
retain_responses: false
timeout_seconds: 90
system_prompt: "Complete the user's task. Return your final answer."
```

To compare models, add entries to the same list. A dry run checks the complete plan without a key. The first-attempt cost ceiling assumes both token caps for every request. Requests use a conservative UTF-8 byte count plus framing overhead for input admission. Each dispatched attempt reserves both full token limits at your configured prices. A successful response replaces that reservation with a usage-based estimate. An interrupted or failed request keeps its reservation because billing is unknown. The configured dollar limit controls these estimates; your provider determines the invoice. Latency measures the final successful request, excluding retry backoff.

Run the same command with `--resume RUN_ID` to continue. The runner checks the suite bytes, skill hashes, models, trials, seed, token caps and response-retention choice. Completed observations are reused. The call limit includes retries and attempts left in flight at interruption. You can raise execution or spending limits to continue. The journal prevents two processes from sending requests for the same run concurrently.

## Tasks and grading

For a worked example with typical inputs, boundary cases, controls and deterministic assertions, see [Build a suite for your own skill](https://github.com/timeqx/skillstack/blob/v0.2.1/docs/authoring-suites.md). Native agent benchmarking is experimental and requires local GGUF weights and a Linux container runtime.

Set `temperature` within a model entry for compatible local or cloud models. Anthropic accepts 0 through 1 and OpenAI accepts 0 through 2 on supported models. Local defaults to greedy decoding. OpenAI reasoning models can accept `reasoning_effort: low`, `medium`, or `high`. Model compatibility is provider-specific. `timeout_seconds` and `system_prompt` apply to the experiment. For local Codex and Claude Code benchmarks, follow the [native runtime setup](https://github.com/timeqx/skillstack/blob/v0.2.1/native/README.md).

The five bundled YAML suites contain 60 original tasks. Code review uses a closed catalog of 20 defect labels. Extraction uses typed JSON fields. Instruction following and unrelated control tasks use exact text. The interference suite mixes plain text, casing and JSON contracts. Prompts, expected values and sample skills are editable after initialization.

```yaml
version: 1
name: receipt
tasks:
  - id: receipt-01
    name: Extract a quantity
    prompt: "Received seven mugs. Return a JSON object with numeric field quantity."
    assertions:
      - type: json_equals
        path: quantity
        value: 7
```

Supported checks are `equals` (trims surrounding response whitespace), case-sensitive `contains`, `json_valid`, `json_equals` and `json_contains` (array membership). JSON checks parse the entire response. A dotted path selects object fields; an omitted path selects the whole document. Every assertion must pass for task success. Only the task prompt and selected skill bodies reach the model. Skills are read from `SKILL.md` files with YAML frontmatter. This instruction-mode benchmark measures the injected Markdown body. Native discovery, references and script execution are outside its scope.

## Reading results

Use `skillstack diff BEFORE AFTER --strict-comparability --max-drop-pp 5` to gate CI. Strict mode also works on its own. It rejects changed recorded settings, mode, CLI version, configuration plan, native agent, image or weights. Skill revisions remain eligible for comparison. The benchmark suite hash must match in every mode. A provider can change a model alias upstream, so pin model versions when available.

JSON assertions can set `allow_markdown_fence: true` to accept one complete JSON code block. The default requires bare JSON. New journals record each failed assertion’s index, type, path and expected value even when response retention is off.

Use `matrix --both-orders` to measure each pair in both directions. The report shows a directional matrix and the paired change when the order is reversed. `ablate` evaluates a full stack and each leave-one-out subset, preserving the supplied order. Its reported delta is the change after removal. `--installed codex` or `--installed claude-code` selects discovered skills; inspect them first with `discover`.

The recommendation picks the highest observed success, then the fewest mean tokens, including baseline as a candidate. The efficiency ranking uses percentage-point lift per 1,000 mean input-plus-output tokens. The HTML report also lists assertion failures. `diff` flags changed skill hashes and experimental settings. For CI, `--max-drop-pp N` exits nonzero if any matched configuration drops by more than N percentage points or required results go missing. Add `--configuration NAME` to gate a specific configuration.

The runner interleaves configurations in seeded random order for each task and trial. Each request starts with a fresh conversation. The journal records model-reported token counts for live providers and synthetic byte counts for mock. The output bundle under `.skillstacklab/runs/RUN_ID/` includes the manifest, effective config, `results.jsonl` attempt/result records, summary JSON, and standalone HTML. Response bodies are saved only when `retain_responses` is enabled.

Interaction equals **paired success − first skill success − second skill success + baseline success**. Compare the pair to the best single skill and to the baseline separately. All differences use percentage points. Confidence intervals use 1,000 seeded bootstrap samples of tasks, keeping all conditions and repeats for each task together. Intervals describe variation across the sampled tasks. Small suites, ceiling effects and repeated deterministic decoding limit generalization. JSON also includes per-trial variability, assertion pass rates, successes per estimated dollar, and task/trial regressions.

## Development

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv build
```

CI tests the wheel outside the checkout on Windows, macOS and Linux and exercises the native container controls on Linux. Published experiments include the [formatting benchmark](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/formatting/README.md), [cross-language review holdout](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/holdout/README.md), [native agent study](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/native-discovery/README.md) and [Gemini and OpenCode Go live checks](https://github.com/timeqx/skillstack/blob/v0.2.1/studies/cloud/README.md).
