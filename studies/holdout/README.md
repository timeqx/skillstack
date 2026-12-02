# Review skills on 18 held-out changes

The original 12-task Python study found a +20.8 percentage-point interaction between data-flow and privacy-review. We froze 18 fresh Python, SQL, JavaScript and TypeScript changes, the same two skills and a single primary comparison before inspecting model answers. Each model saw all four configurations twice per task, producing 144 observations per model. [Design](design.md) · [Suite and graders](suite.yaml) · [Original study](../review/README.md)

| Measure | Qwen2.5-Coder 1.5B | Qwen3 Instruct 4B |
| --- | ---: | ---: |
| Baseline | 3/36 | 16/36 |
| Data flow | 0/36 | 15/36 |
| Privacy review | 2/36 | 10/36 |
| Both skills | 2/36 | 4/36 |
| Interaction (95% task-bootstrap interval) | +8.3 pp [0.0, +22.2] | −13.9 pp [−44.4, +19.4] |
| Both skills vs. baseline | −2.8 pp | −33.3 pp |
| Both skills vs. best individual | 0.0 pp | −30.6 pp |

The interaction had the original sign on the smaller coder model and changed sign on the 4B model. Both intervals include zero. Neither model improved over its own baseline with the pair installed. Each interval resamples 18 distinct tasks. Greedy repeats and the shared Qwen model lineage limit generalization. [Coder results](coder/results.jsonl) · [Coder HTML report](coder/report.html) · [Instruct results](instruct/results.jsonl) · [Instruct HTML report](instruct/report.html)

### Model calibration

With llama.cpp's automatic reasoning setting, the non-thinking 4B checkpoint returned an empty final answer on all 144 requests. We retained the original journal and checked a separate one-field JSON prompt. Explicitly selecting `--reasoning off` produced a visible final JSON answer. We then repeated every holdout condition with the same suite, graders, weights, sampling and output limit. All 144 final answers were nonempty. The table reports the calibrated run. [Original manifest](calibration-manifest.json) · [Original observations](calibration-results.jsonl)

### Reproduce

Use llama.cpp build `b8407` and Q4_K_M GGUFs. The coder file SHA-256 is `f530705d447660a4336c329981af164b471b60b974b1d808d57e8ec9fe23b239`. The instruct file SHA-256 is `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. [Coder weights](https://huggingface.co/bartowski/Qwen2.5-Coder-1.5B-Instruct-GGUF/blob/1af47f78b1f9b0c242fabe43f7a365d5a67f3207/Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf) · [Instruct weights](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b8407)

Start the server for the chosen checkpoint. The study ran one model at a time on Windows with four CPU threads.

```sh
llama-server -m Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf --alias qwen2.5-coder-1.5b-q4 --host 127.0.0.1 --port 18875 -t 4 -c 4096 -np 1 --seed 42
llama-server -m Qwen3-4B-Instruct-2507-Q4_K_M.gguf --alias qwen3-4b-instruct-2507-q4 --host 127.0.0.1 --port 18876 -t 4 -c 4096 -np 1 --seed 42 --cache-ram 0 --reasoning off
```

In a second shell run the matching configuration from the repository root.

```sh
skillstack matrix --config studies/holdout/coder.yaml --suite studies/holdout/suite.yaml --skill studies/review/skills/data-flow --skill studies/review/skills/privacy-review
skillstack matrix --config studies/holdout/instruct.yaml --suite studies/holdout/suite.yaml --skill studies/review/skills/data-flow --skill studies/review/skills/privacy-review
```
