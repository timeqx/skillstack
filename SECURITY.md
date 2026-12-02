# Security

Report security issues privately through the repository’s GitHub security advisory channel when available, or contact the maintainer privately through their GitHub profile. Include the version, affected command, observed behavior and redacted inputs. Keep provider keys and private skill contents out of issue reports.

Cloud instruction benchmarks transmit the suite’s task prompts, base instructions and selected skill bodies to the configured provider. Grading happens locally. The API key comes from the environment. Response retention is opt-in. Assertion diagnostics can contain expected values, and native session traces include tool names. Review run bundles before sharing them.

Native trials use a fresh unprivileged Linux container, a read-only root filesystem and no external network. The weights file is its only host bind mount. The runner copies selected skill instructions and text references into temporary storage. Use a trusted container image and GGUF. See [native setup](native/README.md) for supported tools and limits.
