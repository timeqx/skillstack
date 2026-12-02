# Experimental native agent benchmarks

Run Codex or Claude Code against local GGUF weights in a fresh Linux x86-64 container per trial. The image includes pinned agent CLIs and llama.cpp. Model quality, context length and tool-calling ability affect whether an agent actually opens a skill or reference.

Build the image on a Linux x86-64 Docker or Podman engine. Docker Desktop and a running Podman machine can provide that engine on Windows. The build fetches the runtime dependencies once.

```sh
docker build -t localhost/skillstack-native:0.2.1 native
```

For Podman, substitute `podman build` and set `SKILLSTACK_CONTAINER_RUNTIME=podman` if both runtimes are installed. Create a native settings file:

```yaml
models:
  - provider: local
    model: qwen2.5-coder-1.5b-q4
max_input_tokens: 65536
native_context_tokens: 8192
max_output_tokens: 256
native_max_requests: 4
timeout_seconds: 180
concurrency: 1
retries: 0
max_cost: 0
```

From the repository root, supply a local GGUF file and an explicit suite and skill:

```sh
skillstack run --agent codex --weights /path/to/model.gguf --config native.yaml --suite studies/review/suite.yaml --skill studies/review/skills/contract-review
skillstack run --agent claude-code --weights /path/to/model.gguf --config native.yaml --suite studies/review/suite.yaml --skill studies/review/skills/privacy-review
```

SkillStack mounts only the GGUF as read-only, copies selected `SKILL.md` files and text references into the agent’s project skill directory, and gives the agent the task prompt. Each session has an ephemeral home, a read-only root filesystem, four CPUs, 4 GiB of memory and no external network. Claude Code can use Read and Skill. Codex runs with its read-only sandbox. The local Responses adapter exposes function tools supported by llama.cpp. Script and asset directories are outside this profile.

`max_calls` counts agent sessions, including retries. The internal loopback gateway limits model requests per session, reserves a conservative input byte allowance for each request and caps generated tokens per exchange. Usage in the journal is the agent’s total across its session. Use larger input allowances for native system instructions and tool schemas. The wall-clock timeout covers startup and inference. API charges are zero; CPU time and memory are local resources.

The manifest records the image ID, weights SHA-256 and skill resource hashes. Each successful journal row includes a native trace with the observed inference-request count, tool names and staged files read during the trial. File access times include runtime discovery scans. An opened file alone cannot establish that its instructions influenced the answer.

`native_context_tokens` sets the llama.cpp context independently of the gateway's input byte allowance. Match it to the model and available memory. The default uses the sum of the input and output caps. `native_reasoning` defaults to `auto`. For a non-thinking checkpoint that requires explicit selection, use `native_reasoning: "off"`. Empty final messages fail the session.

With the versioned image built, run the container integration test on Linux or a Linux VM. It checks the process and filesystem restrictions, gateway limits, and timeout cleanup using a local inference recorder. The [agent study](../studies/native-discovery/README.md) exercises actual inference with both CLIs.

```sh
SKILLSTACK_TEST_NATIVE=1 uv run --locked pytest tests/test_native_runtime.py
```
