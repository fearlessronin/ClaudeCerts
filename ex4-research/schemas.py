"""Pydantic schemas for subagent output. Every result is validated in code, never trusted as-is."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class Finding(BaseModel):
    claim: str = Field(min_length=1)
    evidence_excerpt: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    source_title: str = Field(min_length=1)
    publication_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class ErrorInfo(BaseModel):
    failure_type: str
    attempted_query: str
    partial_results: Any = None  # "anything you got": the model returns lists or objects
    alternatives: list[str] | str | None = None  # the model sends a list or a sentence


class SubagentResult(BaseModel):
    status: Literal["ok", "partial", "failed"]
    findings: list[Finding] = Field(default_factory=list)
    error: ErrorInfo | None = None

    @model_validator(mode="after")
    def error_matches_status(self) -> SubagentResult:
        if self.status == "failed" and self.error is None:
            raise ValueError("status 'failed' requires error context")
        if self.status == "ok" and self.error is not None:
            raise ValueError("status 'ok' must not carry an error")
        return self
