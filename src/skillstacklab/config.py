import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

DATA = Path(__file__).with_name("data")
Text = Annotated[str, Field(min_length=1)]
Rate = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Assertion(Schema):
    type: Literal["json_valid", "json_equals", "json_contains", "equals", "contains"]
    path: str = ""
    value: JsonValue = None
    allow_markdown_fence: bool = False

    @model_validator(mode="after")
    def arguments(self):
        if self.allow_markdown_fence and not self.type.startswith("json_"):
            raise ValueError("allow_markdown_fence applies to JSON assertions")
        if (self.type != "json_valid") != ("value" in self.model_fields_set):
            raise ValueError("Only json_valid omits value")
        if self.type in {"contains", "equals"} and not isinstance(self.value, str):
            raise ValueError("Text assertions need a string value")
        if "path" in self.model_fields_set and self.type not in {"json_equals", "json_contains"}:
            raise ValueError("Only JSON field assertions accept a path")
        return self


class Task(Schema):
    id: Text
    name: Text
    prompt: Text
    assertions: list[Assertion] = Field(min_length=1)


class Suite(Schema):
    version: Literal[1]
    name: Text
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({t.id for t in self.tasks}) != len(self.tasks):
            raise ValueError("Duplicate task IDs")
        return self


class Model(Schema):
    provider: Literal["mock", "openai", "anthropic", "gemini", "opencode-go", "local"]
    model: Text
    input_per_million: Rate | None = None
    output_per_million: Rate | None = None
    local_port: int | None = Field(None, ge=1, le=65535)
    temperature: float | None = Field(None, ge=0, le=2, allow_inf_nan=False)
    reasoning_effort: Literal["low", "medium", "high"] | None = None

    @property
    def label(self):
        return f"{self.provider}/{self.model}"

    @model_validator(mode="after")
    def prices(self):
        if self.reasoning_effort and self.provider != "openai":
            raise ValueError("reasoning_effort requires an OpenAI model that supports it")
        if self.temperature is not None and (
            self.provider == "mock" or (self.provider == "anthropic" and self.temperature > 1)
        ):
            raise ValueError("Unsupported temperature for this provider")
        if self.provider in {"openai", "anthropic", "gemini", "opencode-go"} and (
            not self.input_per_million or not self.output_per_million
        ):
            raise ValueError("Set positive input_per_million and output_per_million prices")
        if self.provider != "local" and self.local_port is not None:
            raise ValueError("local_port applies only to the local provider")
        return self

    def cost(self, inputs, outputs):
        return (
            inputs * (self.input_per_million or 0) + outputs * (self.output_per_million or 0)
        ) / 1_000_000


class Settings(Schema):
    models: list[Model] = Field(min_length=1)
    repeat: int = Field(1, ge=1)
    seed: int = 42
    concurrency: int = Field(2, ge=1, le=64)
    retries: int = Field(1, ge=0, le=5)
    max_input_tokens: int = Field(4096, ge=1)
    max_output_tokens: int = Field(256, ge=1)
    max_calls: int = Field(2000, ge=1)
    max_cost: Rate = 1.0
    retain_responses: bool = False
    system_prompt: Text = "Complete the user's task. Return your final answer."
    timeout_seconds: float = Field(90, gt=0, allow_inf_nan=False)
    native_max_requests: int = Field(4, ge=1, le=32)
    native_context_tokens: int | None = Field(None, ge=512)
    native_reasoning: Literal["auto", "on", "off"] = "auto"

    @model_validator(mode="after")
    def unique_models(self):
        if len({m.label for m in self.models}) != len(self.models):
            raise ValueError("Duplicate provider/model entries")
        return self


@dataclass(frozen=True)
class Skill:
    name: str
    instructions: str
    digest: str
    directory: Path | None = None


class Frontmatter(Schema):
    name: Annotated[str, Field(min_length=1, max_length=64)]
    description: Annotated[str, Field(min_length=1, max_length=1024)]
    license: str | None = None
    compatibility: Annotated[str, Field(min_length=1, max_length=500)] | None = None
    metadata: dict[str, str] | None = None
    allowed_tools: str | None = Field(None, alias="allowed-tools")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(data):
    return digest(json.dumps(data, sort_keys=True, ensure_ascii=False).encode())


def load_skill(path):
    file = path / "SKILL.md" if path.is_dir() else path
    if file.name != "SKILL.md":
        raise ValueError(f"{file}: expected a skill directory or SKILL.md")
    content = file.read_bytes()
    match = re.fullmatch(
        r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n(.*))?",
        content.decode("utf-8-sig").replace("\r\n", "\n"),
        re.DOTALL,
    )
    if not match:
        raise ValueError(f"{file}: missing YAML frontmatter")
    meta = Frontmatter.model_validate(yaml.safe_load(match[1]))
    name = meta.name
    if (
        not all(part.isalnum() for part in name.split("-"))
        or name.lower() != name
        or name != file.resolve().parent.name
    ):
        raise ValueError(f"{file}: invalid skill name or directory name mismatch")
    if not meta.description.strip():
        raise ValueError(f"{file}: empty description")
    instructions = (match[2] or "").strip()
    if not instructions:
        raise ValueError(f"{file}: instruction mode needs a Markdown body")
    return Skill(name, instructions, digest(content), file.resolve().parent)


def read_yaml(path, schema):
    return schema.model_validate(yaml.safe_load(path.read_text(encoding="utf-8-sig")))
