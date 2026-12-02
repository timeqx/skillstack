# **SkillStack — original development roadmap**

**Name:** SkillStack\
**Command:** `skillstack` (also `skillstacklab`)\
**Tagline:** Don't just install skills. Measure them.\
**Type:** Open-source AI evaluation and benchmarking CLI\
**Target users:** AI developers, agent skill creators, researchers and developers using AI coding assistants.

I would position SkillStack as **a testing tool for AI skills, similar to how developers use unit tests to verify their code.**

Instead of trusting that an AI skill makes an agent smarter, developers can measure whether it actually improves performance, introduces regressions or wastes tokens.

The project should prioritize three things: simplicity, reproducible experiments and transparent results.

## **1. Important discovery before development**

I checked GitHub and PyPI, and there is already a package named [skillproof](https://pypi.org/project/skillproof/?utm_source=chatgpt.com) that performs skill benchmarking, repeated trials, confidence intervals, token tracking and HTML reporting.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://pypi.org\&sz=32)

PyPI



NVIDIA's [SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator?utm_source=chatgpt.com) also supports live agent comparisons, security scanning and automated evaluation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



This doesn't mean we should abandon the idea. However, I would give our project a stronger distinguishing feature:

**Skill interaction testing — discovering whether multiple installed skills help, duplicate, interfere with or contradict each other.**

Most importantly, it should answer questions like:

- Is this skill actually worth installing?
- Which of my installed skills should I remove?
- Does combining two good skills make the AI worse?
- Did updating a skill introduce a regression?
- Which combination of skills is most cost-effective for my model?

The project uses SkillStack as its name and skillstacklab as its distribution name.

## **2. Product vision**

The CLI becomes an experimental laboratory for AI skills, where developers can measure not only individual skills but their entire collection.

# **skillstack.**

v0.1.0 concept

EXAMPLE BENCHMARK · SYNTHETIC DATA

## **Code review benchmark**

50 tasks · 1 model · 4 configurations

No skills

**64%**

Code Reviewer

**86%**

Security Auditor

**78%**

Both skills installed

**60%**

Best individual improvement

# **+22 pp**

Combined vs. best individual

# **−26 pp**

Combined token usage

# **+42%**

Combined latency

# **+2.4s**

**Potential skill interference detected**

Both skills improve performance independently, but combining them reduces task success below the baseline.

That is the kind of result that would make the project genuinely interesting to developers.

A recent October 2026 research preprint also investigates conflicts between co-installed coding-agent skills, including cases where tasks appear successful despite important skill instructions being ignored. This gives us a real research problem to build around.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://pith.science\&sz=32)

pith.science



## **3. Core features**

| Feature                  | Description                                    | Priority |
| ------------------------ | ---------------------------------------------- | -------- |
| Baseline testing         | Evaluate an AI without skills                  | P0       |
| Skill testing            | Evaluate an AI with a specific skill           | P0       |
| Skill comparison         | Compare multiple individual skills             | P0       |
| Skill interaction        | Test combinations of installed skills          | P0       |
| Model comparison         | Compare skill effectiveness across models      | P0       |
| Deterministic grading    | Validate outputs against predefined assertions | P0       |
| Repeated trials          | Measure performance consistency                | P0       |
| Cost control             | Estimate usage and enforce configured limits   | P0       |
| HTML reports             | Generate portable visual reports               | P0       |
| Offline demo             | Explore the CLI without API credentials        | P0       |
| Skill regression         | Compare old and new versions                   | P1       |
| Native agent testing     | Test skill discovery and tool execution        | P1       |
| Skill recommendations    | Identify which skills are worth keeping        | P1       |
| GitHub Actions           | Automatically detect regressions               | P1       |
| Skill stack optimization | Find efficient skill combinations              | P2       |
| Public benchmarks        | Publish reproducible community results         | P2       |

P0 is required for the initial release. P1 and P2 should follow once the evaluation engine is reliable.

## **4. Technology stack**

I recommend Python for this project. Unlike a performance-sensitive filesystem CLI such as Be4fter, most execution time here will be spent waiting for AI inference, so Rust would provide relatively little practical speed improvement.

| Component            | Technology                            |
| -------------------- | ------------------------------------- |
| Language             | Python 3.12+                          |
| CLI framework        | Typer                                 |
| Terminal interface   | Rich                                  |
| HTTP client          | HTTPX                                 |
| Configuration        | YAML                                  |
| Data validation      | Pydantic                              |
| Concurrent execution | asyncio                               |
| Statistics           | Python statistics + bootstrap methods |
| Local storage        | JSON / JSONL                          |
| HTML reporting       | Jinja2                                |
| Testing              | pytest                                |
| Linting              | Ruff                                  |
| Package management   | uv                                    |
| Distribution         | PyPI / GitHub                         |
| License              | MIT                                   |
| Supported OS         | Windows, macOS, Linux                 |

**Design principles:** Local-first, bring your own API key, minimal dependencies, no mandatory accounts, no hosted backend and no telemetry by default.

## **5. CLI experience**

Both `skillstacklab` and `skillstack` invoke the CLI.

### **Installation**

```
pipx install skillstacklab
```

Or run without permanent installation:

```
uvx skillstacklab demo
```

### **CLI commands**

| Command    | Purpose                                      |
| ---------- | -------------------------------------------- |
| `init`     | Initialize a benchmark project               |
| `doctor`   | Check environment and provider configuration |
| `demo`     | Run a free offline demonstration             |
| `validate` | Validate skills and benchmark configuration  |
| `run`      | Execute a benchmark                          |
| `compare`  | Compare individual skills                    |
| `matrix`   | Evaluate skill combinations                  |
| `report`   | Generate a report from saved results         |
| `history`  | View previous benchmarks                     |
| `diff`     | Compare two benchmark runs                   |

### **Example usage**

Test a skill against the baseline:

```
skillstacklab run \
  --skill ./code-reviewer \
  --suite ./benchmarks/review.yaml
```

Compare two skills:

```
skillstacklab compare \
  --skill ./reviewer-a \
  --skill ./reviewer-b
```

Test combinations:

```
skillstacklab matrix \
  --skills ./skills \
  --max-combination 2
```

Repeat an experiment:

```
skillstacklab run --repeat 5
```

Preview costs without calling any AI model:

```
skillstacklab run --dry-run
```

Set a spending limit:

```
skillstacklab run --max-cost 3.00
```

Generate a report from completed runs:

```
skillstacklab report --format html
```

## **6. System architecture**

**CLI interface**

Commands · configuration · validation

**Experiment planner**

Tasks × skills × models × trials

**Evaluation engine**

Scheduling · isolation · retries · budgets

**Skill loader**

SKILL.md · metadata

**Model adapters**

OpenAI · Anthropic · Mock

**Grading engine**

Assertions · accuracy · instruction compliance

**Statistical analysis**

Skill lift · interference · confidence intervals

**Terminal**

**JSON**

**HTML**

Each module should be independently testable. Adding another AI provider should not require rewriting the benchmark or reporting engines.

## **7. Supported skills**

Support the existing [Agent Skills specification](https://agentskills.io/specification?utm_source=chatgpt.com) rather than inventing a proprietary format.

```
code-reviewer/
├── SKILL.md
├── references/
├── scripts/
└── assets/
```

The standard defines skill metadata, instructions and optional supporting resources.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://agentskills.io\&sz=32)

Agent Skills



There should eventually be two distinct evaluation modes:

| Mode              | Behavior                                                                                 |
| ----------------- | ---------------------------------------------------------------------------------------- |
| Instruction mode  | Injects skill instructions directly into the model context                               |
| Native agent mode | Installs skills into an actual agent runtime and observes skill activation and execution |

Start with instruction mode because it is much simpler to build and supports controlled experiments across multiple model providers.

However, reports must explicitly state that instruction mode does **not** measure real-world skill discovery, resource loading or script execution. Native agent integration will address this limitation later.

## **8. Benchmark dataset**

The project should ship with original, reviewed benchmark tasks so developers can use it immediately.

| Benchmark             | Tasks  | Evaluation method                      |
| --------------------- | ------ | -------------------------------------- |
| Code review           | 20     | Expected bug identification            |
| Data extraction       | 10     | JSON structure and field accuracy      |
| Instruction following | 10     | Required rule compliance               |
| Irrelevant tasks      | 10     | Unwanted skill influence               |
| Skill interference    | 10     | Preservation of individual skill rules |
| **Total**             | **60** |                                        |

Initially, avoid complicated tasks that depend on subjective AI judging. Deterministic checks are cheaper, easier to verify and more reproducible.

### **Example benchmark file**

`benchmarks/code-review.yaml`

```
version: 1
name: code-review

tasks:
  - id: review-001
    name: Detect division by zero

    prompt: |
      Review this Python function.
      Return a JSON object with a bugs array.

      def calculate(a, b):
          return a / b

    assertions:
      - type: json_valid

      - type: json_contains
        path: bugs
        value: division_by_zero

  - id: review-002
    name: Identify mutable default argument

    prompt: |
      Review this Python function.
      Return a JSON object with a bugs array.

      def append(item, items=[]):
          items.append(item)
          return items

    assertions:
      - type: json_valid

      - type: json_contains
        path: bugs
        value: mutable_default_argument
```

Users can contribute new tasks through pull requests without needing to modify the evaluation engine.

## **9. Evaluation methodology**

This is the most important engineering component of the project.

### **Controlled experiments**

CONFIGURATION 1

**Baseline**

Model

No skills installed

CONFIGURATION 2

**Skill A**

Model + A

Code Reviewer

CONFIGURATION 3

**Skill B**

Model + B

Security Auditor

CONFIGURATION 4

**Combined**

Model + A + B

Both skills loaded

All four configurations must receive identical tasks, equivalent settings and fresh conversation contexts. Randomize or interleave their execution order to reduce systematic bias.

### **Measurements**

| Metric                 | Calculation                               |
| ---------------------- | ----------------------------------------- |
| Task success           | Passed tasks ÷ evaluated tasks            |
| Skill lift             | Skill success rate − baseline rate        |
| Consistency            | Variation across repeated trials          |
| Token usage            | Provider-reported input and output tokens |
| Estimated cost         | Usage × configured provider prices        |
| Efficiency             | Successful tasks per dollar               |
| Latency                | Median and 95th-percentile response time  |
| Regression             | Tasks that passed before but now fail     |
| Instruction compliance | Required skill rules followed             |

### **Signature feature: Skill interaction analysis**

Measure whether two skills complement or interfere with one another.

\\[ I\_{AB}=S\_{AB}-S_A-S_B+S_0 \\]

Where each \\(S\\) represents the success rate of that configuration.

### **Interactive skill interference simulator**

Adjust the success rates to see how skill interactions are measured.

Baseline

**64%**

Skill A

**86%**

Skill B

**78%**

Combined skills

**60%**

Interaction effect

# **-40 pp**

Combined vs. best skill

# **-26 pp**

Negative interaction: the combined improvement is smaller than the additive expectation.

Illustrative calculation only. Actual conclusions require repeated trials, uncertainty estimates and task-level analysis.Reset example

The report should distinguish negative interaction from an actual performance regression. They are not always the same thing.

## **10. Execution and cost management**

One major problem with evaluation frameworks is that experiments can become expensive extremely quickly.

### **Benchmark cost estimator**

Number of tasks

**20**

Number of skills

**3**

Number of models

**2**

Trials per task

**3**

Include pairwise skill combinations

Assumed cost per inference call (USD)

Inference calls

# **840**

Estimated cost

# **$1.68**

7 configurations. Excludes retries, judge calls and multi-turn agent execution. The price per call is an illustrative assumption, not a provider quote.

The execution engine should support dry runs, configurable concurrency, rate-limit handling, resumable experiments, per-request token limits and conservative spending controls. Actual provider usage must be reported separately from estimates.

Exhaustive combinations should be disabled by default. Pairwise testing is a more manageable starting point.

## **11. Terminal UI design**

The CLI should feel polished and minimal, not like a debugging script.

Example terminal output:

```
 skillstacklab v0.1.0
 Measure what your skills actually change.

 Experiment
 ───────────────────────────────────────
 Suite         code-review
 Model         configured-model
 Tasks         20
 Skills        2
 Trials        3
 Configs       4
 Planned runs  240

 Running benchmark...
 ██████████████████████████████ 100%

 RESULTS
 ───────────────────────────────────────
 Configuration         Pass    Tokens
 Baseline              65%       820
 Code Reviewer         85%       980
 Security Auditor      75%     1,050
 Combined              60%     1,410

 Skill interaction     -35 pp
 Best individual lift  +20 pp

 Potential interference detected.

 Report: .skillstacklab/runs/001/report.html
```

These are mock results for designing the interface.

## **12. Repository structure**

```
skillstacklab/
├── src/
│   └── skillstacklab/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── schemas.py
│       │
│       ├── engine/
│       │   ├── planner.py
│       │   ├── runner.py
│       │   ├── scheduler.py
│       │   └── budget.py
│       │
│       ├── adapters/
│       │   ├── base.py
│       │   ├── openai.py
│       │   ├── anthropic.py
│       │   └── mock.py
│       │
│       ├── skills/
│       │   ├── loader.py
│       │   └── validator.py
│       │
│       ├── evaluation/
│       │   ├── assertions.py
│       │   ├── metrics.py
│       │   ├── statistics.py
│       │   └── interaction.py
│       │
│       ├── reporting/
│       │   ├── terminal.py
│       │   ├── json.py
│       │   ├── html.py
│       │   └── templates/
│       │
│       └── storage/
│           ├── runs.py
│           └── manifest.py
│
├── benchmarks/
├── examples/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docs/
├── .github/
│   └── workflows/
├── pyproject.toml
├── README.md
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
└── CHANGELOG.md
```

## **13. Reproducibility and security**

Every completed benchmark should generate an experiment bundle.

```
.skillstacklab/runs/experiment-001/
├── manifest.json
├── config.yaml
├── results.jsonl
├── summary.json
└── report.html
```

The manifest records the model identifier, CLI version, skill content hashes, benchmark hash, settings, provider, trial count and execution date.

This gives other developers the information necessary to reproduce the experiment, although identical model responses cannot be guaranteed.

Security requirements include keeping API keys in environment variables, treating skill contents as untrusted, preventing graders from leaking expected answers into model context, sanitizing generated reports, and making raw response retention configurable.

The MVP should not automatically execute scripts found inside downloaded skills. Native agent execution must introduce proper sandboxing rather than relying on temporary directories alone.

## **14. Development roadmap**

**01**

**Foundation**

Week 1 · Suggested milestone

Project setup, CLI commands, YAML schema, skill loader and mock model adapter.

**02**

**Evaluation engine**

Week 2

Live model adapters, baseline comparisons, deterministic assertions, retries and budget controls.

**03**

**Interaction analysis**

Week 3

Combination testing, repeated trials, confidence intervals, regression detection and benchmark fixtures.

**04**

**Reporting and release**

Week 4

HTML reports, documentation, cross-platform CI, real benchmark results and public package release.

**05**

**Advanced functionality**

Post-MVP

Native Codex and Claude Code adapters, skill activation tracing, stack optimization and public benchmark contributions.

## **15. MVP acceptance criteria**

### **MVP release checklist**

0/13

Installable on Windows, macOS and Linux

Offline demo works without an API key

Supports at least two live model providers

Loads valid SKILL.md instruction files

Compares baseline, individual skills and paired skills

Ships 60 reviewed benchmark tasks

Supports repeated trials and uncertainty estimates

Enforces configured execution and budget limits

Resumes interrupted experiments

Exports terminal, JSON and standalone HTML reports

Never executes untrusted skill scripts automatically

Passes automated tests and cross-platform CI

Includes at least one real, reproducible benchmark study

## **16. Why this would impress employers**

This project demonstrates substantially more than connecting an application to an LLM API.

| Competency            | Demonstrated through                               |
| --------------------- | -------------------------------------------------- |
| AI engineering        | Multi-provider inference and evaluation            |
| Research engineering  | Controlled experiments and reproducibility         |
| Data science          | Statistical analysis and interaction effects       |
| Software architecture | Modular evaluation engines and adapters            |
| Systems engineering   | Concurrent execution, retries and resource budgets |
| AI safety             | Isolation and untrusted skill handling             |
| Developer experience  | CLI, documentation and portable reports            |
| DevOps                | Automated tests, CI and package distribution       |

The strongest portfolio deliverable would be a published technical study using your own CLI, such as *When Good AI Skills Make Bad Combinations: An Empirical Evaluation of Agent Skill Interference.*

Publish the benchmark dataset, configuration, raw or appropriately redacted results, methodology and limitations alongside the code. That makes your project both an engineering tool and a verifiable research contribution.

## **17. Final product direction**

# **skillstacklab.**

## **Your AI skills. Under test.**

An open-source CLI for benchmarking, comparing and debugging AI skill combinations.

Controlled AI experiments

Skill interference detection

Reproducible performance reports

Local-first and transparent

Open source · Cross-platform · Bring your own model

**My recommended scope:** Build the lightweight evaluation engine first, but make skill interaction testing the flagship feature rather than just another A/B benchmarking tool.

This document preserves the original proposal and its illustrative examples. See the [changelog](../CHANGELOG.md) and [recorded studies](../studies/) for shipped functionality and measurements.

I would avoid building a web dashboard, marketplace, autonomous skill generator or hosted service until the CLI itself proves useful. The scientific credibility of the results should be the project's biggest selling point.