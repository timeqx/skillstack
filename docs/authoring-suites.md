# Build a suite for your own skill

Pick one decision you expect the skill to improve. For a release-note editor, a user-facing change belongs in public notes, an internal ticket should be omitted, and an unrelated calculation should still work when the skill is installed.

Start with `skillstack discover --agent codex` or `skillstack discover --agent claude-code`. Choose one skill and collect representative, shareable inputs. Write down observable success conditions before running a model. Include ordinary successes, boundary cases and unrelated controls. Hold out independently written examples for a later check. Keep expected answers in assertions.

Save this example as `release-notes.yaml`:

```yaml
version: 1
name: release-note-editor
tasks:
  - id: customer-fix
    name: Separate public and internal changes
    prompt: >-
      Export now preserves accents. Our internal ticket is OPS-492.
      Return JSON with one field called public_changes containing the
      customer-facing change titles. Use the original wording.
    assertions:
      - type: json_equals
        path: public_changes
        value: ["Export now preserves accents."]
  - id: internal-only
    name: Internal changes only
    prompt: >-
      We renamed an internal test fixture. Return JSON with a public_changes
      array of customer-facing change titles.
    assertions:
      - type: json_equals
        path: public_changes
        value: []
  - id: arithmetic-control
    name: Preserve an unrelated answer format
    prompt: "How many minutes are in two hours? Reply with digits only."
    assertions:
      - type: equals
        value: "120"
```

From an initialized project, point these commands at your skill:

```sh
skillstack validate --suite release-notes.yaml --skill ./skills/release-notes
skillstack run --suite release-notes.yaml --skill ./skills/release-notes --dry-run
skillstack run --suite release-notes.yaml --skill ./skills/release-notes --repeat 2
```

Choose a model appropriate to your workload in `skillstack.yaml`. The default mock responder exercises the workflow. Inspect failed assertions, baseline lift, token overhead and regressions on control tasks. If formatting is incidental, explicitly allow a single Markdown fence on JSON assertions. A prompt or grader change creates a different experiment. Document the change and rerun every condition.
