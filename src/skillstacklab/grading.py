import json
import re


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def same_value(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def grade(answer, assertions):
    fence = re.fullmatch(
        r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", answer.strip(), re.DOTALL | re.IGNORECASE
    )
    try:
        document = json.loads(fence[1] if fence else answer, parse_constant=_reject_constant)
        valid = True
    except ValueError:
        document, valid = None, False
    checks = []
    for rule in assertions:
        if fence and rule.type.startswith("json_") and not rule.allow_markdown_fence:
            passed = False
        elif rule.type == "json_valid":
            passed = valid
        elif rule.type == "equals":
            passed = answer.strip() == rule.value
        elif rule.type == "contains":
            passed = rule.value in answer
        else:
            field = document
            try:
                for key in rule.path.split(".") if rule.path else ():
                    field = field[key]
                if rule.type == "json_equals":
                    passed = valid and same_value(field, rule.value)
                else:
                    passed = isinstance(field, list) and any(
                        same_value(v, rule.value) for v in field
                    )
            except (KeyError, TypeError):
                passed = False
        checks.append(passed)
    return checks
