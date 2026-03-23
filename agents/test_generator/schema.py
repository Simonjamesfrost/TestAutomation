"""Data models for the test generator."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class UserStory(BaseModel):
    title: str
    file_path: str
    content: str                        # Raw markdown/text of the story
    pages: list[str] = Field(default_factory=list)  # Hint: which POMs are needed


class PomMethod(BaseModel):
    name: str
    signature: str                      # e.g. "void enterUsername(String value)"


class PomSummary(BaseModel):
    class_name: str
    package: str
    methods: list[PomMethod] = Field(default_factory=list)

    def to_prompt_block(self) -> str:
        lines = [f"### {self.class_name}"]
        for m in self.methods:
            lines.append(f"  - {m.signature}")
        return "\n".join(lines)


class GeneratedTest(BaseModel):
    story_title: str
    class_name: str
    output_path: str
    java_code: str
    todo_count: int = 0                 # Number of // TODO: needs POM comments
