"""Report renderers: terminal, JSON, SARIF, and a self-contained HTML map."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..budget import Layout
from ..model import BuildFile, Diagnostic


@dataclass
class FileResult:
    """Everything the reports need about one analyzed build file."""

    path: str
    buildfile: BuildFile
    diagnostics: list[Diagnostic]
    layout: Layout
    source: str = ""

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "warning"]

    @property
    def notes(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "info"]


@dataclass
class Report:
    files: list[FileResult] = field(default_factory=list)
    version: str = ""

    @property
    def error_count(self) -> int:
        return sum(len(f.errors) for f in self.files)

    @property
    def warning_count(self) -> int:
        return sum(len(f.warnings) for f in self.files)

    @property
    def note_count(self) -> int:
        return sum(len(f.notes) for f in self.files)

    @property
    def ok(self) -> bool:
        return all(not f.errors for f in self.files)
