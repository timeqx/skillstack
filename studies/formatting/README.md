# Two formatting skills on SmolLM2-135M

On December 2, 2026, SkillStack ran ten short formatting tasks against SmolLM2-135M-Instruct on a local CPU. Each task appeared with no skill, a JSON formatting skill, an uppercase formatting skill, and both skills together. Two greedy trials per condition produced 80 responses. The provider reported token usage on every request.

| Configuration | Passed | Compared with baseline | Input + output tokens |
| --- | ---: | ---: | ---: |
| Baseline | 2/20 | — | 1,598 |
| JSON envelope | 0/20 | −10 pp | 2,028 |
| Uppercase reply | 2/20 | 0 pp | 2,060 |
| Both | 0/20 | −10 pp | 2,472 |

The pair scored 10 percentage points below the better individual skill. Its additive interaction estimate was 0 pp. The JSON skill alone and the pair both lost the same baseline success. The study therefore found no additional loss attributable to the interaction on these tasks.

The only passing task was `pair-009` in the baseline and uppercase conditions. Both responses supplied the requested value under the required lowercase key. The grader allowed extra JSON fields. On another task, the baseline returned a bracketed answer and commentary where the task requested a JSON object. The [raw responses](run/results.jsonl) retain both the text and the per-assertion outcomes.

The model achieved low baseline accuracy, leaving little room to measure further declines. Both greedy repeats gave the same pass/fail pattern. The 95% paired task bootstrap interval for interaction is [0, 0] pp because each observed task contributed exactly zero interaction. Ten formatting prompts and one quantized model provide limited evidence about other workloads, models or native agent behavior.

## Reproduce

Use the pinned quantization (SHA-256 `2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`) and llama.cpp build `b8407`. The recorded run used the Windows x64 CPU build, four inference threads, one server slot, a 2,048-token context and an Intel Core i7-12700. [Model file](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/blob/09816acd5d99df7be770d85ea30822623dab342c/SmolLM2-135M-Instruct-Q4_K_M.gguf) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b8407)

With the binary on your path, start the server from the directory containing the model:

```sh
llama-server -m SmolLM2-135M-Instruct-Q4_K_M.gguf --alias smollm2-135m-q4_k_m --host 127.0.0.1 --port 18874 -t 4 -c 2048 -np 1 --seed 42
```

In a second terminal, from the repository root:

```sh
uv run --locked skillstacklab matrix --config studies/formatting/config.yaml --suite src/skillstacklab/data/benchmarks/skill-interference.yaml --skills src/skillstacklab/data/skills
```

SkillStack sends a fresh chat completion with temperature zero and a 64-token output cap. Task and configuration order use seed 42. Local inference incurred zero API charges. See the [manifest](run/manifest.json), [effective configuration](run/config.yaml), [summary](run/summary.json) and [portable HTML report](run/report.html).
