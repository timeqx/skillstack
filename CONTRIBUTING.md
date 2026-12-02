# Contributing to SkillStack

Use Python 3.12 or newer. Run `uv sync --locked`, then `uv run pytest`, `uv run ruff check .` and `uv build` from the checkout. Use `uv run skillstack demo` to exercise the full offline workflow.

For a new benchmark, give each task a unique ID, a prompt that stands alone, and explicit assertions. Include a passing and failing example when adding a grading rule. Submit synthetic prompts or material you have permission to share. A recorded study should include the model and runtime identifiers, settings, original observations, interpretation and limitations.

For reports, render both a baseline-only run and a pairwise study. Keep the HTML standalone and escape all user-supplied values. For provider changes, exercise the wire contract with a mocked transport and explain any live validation in the pull request.

To publish a release through review, use a branch named `release/X.Y.Z-validation` in this repository and set the package version to `X.Y.Z`. After that PR merges into `main`, CI tests the merged commit, creates its GitHub release, and dispatches `pypi.yml` to upload the same wheel and source archive through the `pypi` environment. A manually pushed version tag still creates a GitHub release after its own tests. Maintainers can dispatch `pypi.yml` on `main` with an existing release tag to publish its verified assets.
