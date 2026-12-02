---
name: privacy-review
description: Review access control and personal data handling in small Python changes.
---
Trace user and tenant identity from the caller to each returned object. Check that authorization and redaction happen before output. Avoid assigning a security finding when the code already enforces the requirement.
