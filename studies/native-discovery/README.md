# Experimental native Codex and Claude Code runs

Each trial launched the pinned agent CLI, llama.cpp and its gateway inside a fresh offline Linux container. Two tasks exercised different parts of the runtime. No cloud credentials or inference services participated.

| Task and model | Codex 0.167.0 | Claude Code 2.1.161 |
| --- | --- | --- |
| Arithmetic control, Qwen2.5-Coder 1.5B | Answered 24 books, passed | Returned an output-limit message, failed |
| Routing group, Qwen3 Instruct 4B, baseline | Answered UNLISTED, missing group as expected | Answered UNLISTED, missing group as expected |
| Routing group, same 4B model, skill installed | Answered UNLISTED, failed | Retrieved MAPLE-731, passed |

The routing prompt omitted the group code. It appeared in the installed skill’s description. The grader looked for the code in every condition, so both baselines scored zero. In both installed trials the trace recorded access to `dispatch-manual/SKILL.md`. Neither agent issued a tool call or opened the desk reference. The successful Claude Code answer demonstrates catalog retrieval on this example. File access alone includes catalog discovery scans. These are single trials with local quantized models.

The arithmetic task tested plain end-to-end completion. Codex answered “3 crates × 8 books/crate = 24 books” in one model request. Claude Code used two capped requests and returned an output-limit message. The journals preserve the answers and usage. [Codex arithmetic](smoke/codex/results.jsonl) · [Claude Code arithmetic](smoke/claude-code/results.jsonl) · [Codex routing](codex/results.jsonl) · [Claude Code routing](claude-code/results.jsonl)

### Explicit invocation

In a follow-up, the user prompt named `$dispatch-manual` and requested the exact code alone. Both agents retrieved the right code with the skill installed. Codex added a sentence and Markdown emphasis. Claude Code invoked its `Skill` tool, used two inference requests and added a sentence. Both answers failed the exact-match assertion as written. The code was present only in the installed skill, and neither trace recorded a read of the individual desk reference. [Prompt and grader](explicit.yaml) · [Codex journal](explicit-codex/results.jsonl) · [Claude Code journal](explicit-claude-code/results.jsonl)

### Reproduce

Build the versioned image from `native/` and obtain the two pinned GGUFs listed in the holdout study. The discovery profile uses an 8,192-token model context, a 96-token cap per exchange and up to three local requests per session. The non-thinking 4B checkpoint requires the explicit reasoning setting recorded in the configuration. Both native runs record their image ID, weight SHA-256, observed request counts, file reads and tool events. [Runtime setup](../../native/README.md) · [Weights](../holdout/README.md) · [Skill](skills/dispatch-manual/SKILL.md)

```sh
for agent in codex claude-code; do
  skillstack run --agent "$agent" --weights Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf --config studies/native-discovery/smoke/config.yaml --suite studies/native-discovery/smoke/suite.yaml
  skillstack run --agent "$agent" --weights Qwen3-4B-Instruct-2507-Q4_K_M.gguf --config studies/native-discovery/config.yaml --suite studies/native-discovery/suite.yaml --skill studies/native-discovery/skills/dispatch-manual
  skillstack run --agent "$agent" --weights Qwen3-4B-Instruct-2507-Q4_K_M.gguf --config studies/native-discovery/config.yaml --suite studies/native-discovery/explicit.yaml --skill studies/native-discovery/skills/dispatch-manual
done
```

The Linux CI container check uses a local inference recorder to test the same gateway and runtime controls without downloading model weights. CI also regrades the saved real-model answers and verifies the recorded suite and skill hashes. [Container test](../../tests/test_native_runtime.py) · [Recorded study test](../../tests/test_study.py)
