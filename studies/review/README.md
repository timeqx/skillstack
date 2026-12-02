# Reviewing Python changes with four skills

Qwen2.5-Coder-1.5B-Instruct reviewed 12 short Python changes involving boundary conditions, data ownership, access control and privacy. Three changes were correct as written. Each prompt provided three possible labels. The model saw each task twice in each of 11 conditions, for 264 observations. The no-skill baseline passed 10 of 24 observations (41.7%).

| Configuration | Passed | Lift vs. baseline |
| --- | ---: | ---: |
| Contract review | 11/24 | +4.2 pp |
| Data flow | 8/24 | −8.3 pp |
| Privacy review | 7/24 | −12.5 pp |
| Structured findings | 10/24 | 0 pp |
| Data flow + privacy review | 10/24 | 0 pp |

Contract review gained one pass over baseline and used 40.0% more tokens. Data flow and privacy review each lost accuracy individually. Together they recovered to baseline, producing a +20.8 pp interaction (paired task-bootstrap 95% interval +4.2 to +41.7 pp). This measures the recovery relative to additive expectations. There were only 12 distinct tasks and six pairwise comparisons. Greedy repeats and this exploratory benchmark provide limited evidence for other models or production review workloads.

### Grading decision

An initial run required a bare JSON document and scored all 264 responses as failures. Inspection showed the model regularly wrapped JSON in Markdown fences. For the recorded follow-up we chose to measure the finding label, accepted one complete JSON fence, and reran every configuration. Extra prose, malformed JSON and incorrect field values still fail. The original formatting study and the CLI’s default strict JSON graders keep their original contracts. [Initial responses](strict-results.jsonl) · [Initial manifest](strict-manifest.json)

### Reproduce

Use llama.cpp build `b8407` with the Q4_K_M quantization of Qwen2.5-Coder-1.5B-Instruct, SHA-256 `f530705d447660a4336c329981af164b471b60b974b1d808d57e8ec9fe23b239`. This run used Windows x64 and an Intel Core i7-12700. The local adapter used temperature zero. [Pinned weights](https://huggingface.co/bartowski/Qwen2.5-Coder-1.5B-Instruct-GGUF/blob/1af47f78b1f9b0c242fabe43f7a365d5a67f3207/Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b8407)

```sh
llama-server -m Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf --alias qwen2.5-coder-1.5b-q4 --host 127.0.0.1 --port 18875 -t 5 -c 4096 -np 1 --seed 42
```

In a second terminal, from the repository root:

```sh
uv run --locked skillstack matrix --config studies/review/config.yaml --suite studies/review/suite.yaml --skills studies/review/skills
```

Inspect the [portable report](run/report.html), [summary](run/summary.json), [manifest](run/manifest.json), and [responses and individual checks](run/results.jsonl).
