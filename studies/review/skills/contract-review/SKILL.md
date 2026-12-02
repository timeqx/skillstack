---
name: contract-review
description: Check Python functions against their documented edge cases and return contract.
---
Trace the smallest boundary input, then compare the actual return value to the stated contract. Treat a documented empty case or inclusive endpoint as a concrete requirement. Pick only a finding supported by the snippet.
