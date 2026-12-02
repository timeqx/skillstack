# Live cloud adapter checks

On December 2, 2026, SkillStack sent the same one-task suite to two hosted endpoints. Each provider returned the exact text `READY`. The prompt was synthetic and each configuration allowed one request, zero retries and an estimated spending limit of USD 0.01.

| Endpoint | Model | Input tokens | Output tokens | Estimated USD |
| --- | --- | ---: | ---: | ---: |
| Google Gemini | gemini-3.5-flash-lite | 20 | 1 | 0.00010000 |
| OpenCode Go | deepseek-v4.1-flash | 49 | 15 | 0.00001635 |

Google used generateContent. OpenCode Go used its OpenAI-compatible chat endpoint. Counts are provider-reported. Dollar amounts use the rates in the two configuration files. These runs establish that authentication, request formatting, response parsing, usage recording and grading worked for those models. Each endpoint saw one prompt. The direct OpenAI and Anthropic adapters have separate HTTP fixture tests.

Set `GEMINI_API_KEY` or `OPENCODE_GO_API_KEY` in the environment and run the corresponding command from the repository root.

```sh
skillstack run --config studies/cloud/gemini.yaml --suite studies/cloud/suite.yaml
skillstack run --config studies/cloud/opencode-go.yaml --suite studies/cloud/suite.yaml
```

The run bundles include effective settings, manifests, individual responses, summaries and portable HTML. [Gemini journal](gemini/results.jsonl) · [OpenCode Go journal](opencode-go/results.jsonl)
