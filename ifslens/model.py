"""Data model for parsed QNX ``mkifs`` build files.

A build file is a flat, line-oriented stream of entries. Each entry is a set of
attributes plus a file specification, and some entries carry an inline file
(a block in braces). The model keeps source positions for every element so that
diagnostics can point at the exact line and column.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional


@dataclass(frozen=True)
class Position:
    """A single point in a build file. Line and column are 0-based."""

    line: int
    col: int

    def as_tuple(self) -> tuple[int, int]:
        return (self.line, self.col)


@dataclass(frozen=True)
class Span:
    """A half-open range of text in a build file."""

    start: Position
    end: Position

    @classmethod
    def from_pairs(cls, start: tuple[int, int], end: tuple[int, int]) -> "Span":
        return cls(Position(*start), Position(*end))

    @property
    def line(self) -> int:
        return self.start.line

    @property
    def col(self) -> int:
        return self.start.col

    @property
    def end_col(self) -> int:
        return self.end.col


@dataclass
class Attribute:
    """One attribute inside a bracketed group, e.g. ``+script`` or ``uid=0``.

    ``boolean`` is True for ``+name``, False for ``-name`` and ``None`` for
    value attributes (``name=value``). ``conditional`` records a leading ``?``,
    which makes the attribute apply only if it has not been set already.
    """

    name: str
    boolean: Optional[bool] = None
    value: Optional[str] = None
    quoted: bool = False
    conditional: bool = False
    span: Span = field(default_factory=lambda: Span(Position(0, 0), Position(0, 0)))
    #: True when the value was not closed by a matching quote.
    unterminated_quote: bool = False

    @property
    def is_boolean(self) -> bool:
        return self.boolean is not None

    def display(self) -> str:
        prefix = "?" if self.conditional else ""
        if self.is_boolean:
            return f"{prefix}{'+' if self.boolean else '-'}{self.name}"
        return f"{prefix}{self.name}={self.value}"


@dataclass
class InlineFile:
    """The ``{ ... }`` body of an entry."""

    text: str
    #: Line index (0-based) of the line holding the opening brace.
    open_line: int
    #: Line index of the closing brace, or None when the file was never closed.
    close_line: Optional[int]
    #: Content on the same line as the opening or closing brace (always an error).
    content_on_brace_line: bool = False
    #: Line index where content starts (open_line + 1 unless content is on the brace line).
    first_content_line: int = 0

    @property
    def size_bytes(self) -> int:
        return len(self.text.encode("utf-8"))


@dataclass
class ScriptLine:
    """A parsed line of a boot script (an entry carrying ``+script``)."""

    text: str
    line: int
    col: int
    modifiers: list[str] = field(default_factory=list)
    #: Environment assignment (``NAME=value``) instead of a command.
    assignment: Optional[tuple[str, str]] = None
    #: Command word, or the internal command name.
    command: Optional[str] = None
    args: list[str] = field(default_factory=list)
    background: bool = False
    comment: bool = False

    @property
    def is_command(self) -> bool:
        return self.command is not None and not self.comment


@dataclass
class Entry:
    """A single build file entry."""

    #: Attributes in effect for this entry (carried attributes merged with own).
    attributes: list[Attribute] = field(default_factory=list)
    #: Attributes written on this entry's own line.
    own_attributes: list[Attribute] = field(default_factory=list)
    #: Target path (the part before ``=``) or plain file specification.
    target: Optional[str] = None
    #: Host path for ``target = host`` entries.
    host: Optional[str] = None
    inline: Optional[InlineFile] = None
    #: True for a line that only sets attributes for later entries.
    attributes_only: bool = False
    #: Number of separate ``[...]`` groups written before the file specification.
    attribute_groups: int = 0
    #: Extra text that followed the file specification (usually a stray token).
    trailing: Optional[str] = None
    raw: str = ""
    span: Span = field(default_factory=lambda: Span(Position(0, 0), Position(0, 0)))
    #: Lines of the entry's own line, for rendered reports.
    line_text: str = ""

    def attr(self, name: str) -> Optional[Attribute]:
        for a in self.attributes:
            if a.name == name:
                return a
        return None

    def attr_value(self, name: str) -> Optional[str]:
        a = self.attr(name)
        if a is None or a.is_boolean:
            return None
        return a.value

    def flag(self, name: str) -> Optional[bool]:
        a = self.attr(name)
        if a is None or not a.is_boolean:
            return None
        return a.boolean

    @property
    def is_script(self) -> bool:
        return self.flag("script") is True

    @property
    def is_bootfile(self) -> bool:
        return self.attr("virtual") is not None

    @property
    def file_type(self) -> str:
        value = self.attr_value("type")
        if value:
            return value.lower()
        if self.target is not None and self.target.endswith("/"):
            return "dir"
        return "file"

    @property
    def target_path(self) -> Optional[str]:
        """Target path in the image, before the prefix attribute is applied."""
        return self.target

    def effective_target(self, prefix: str = "proc/boot") -> Optional[str]:
        """Where the file lands in the target filesystem.

        ``prefix`` is the value of the prefix attribute (``proc/boot`` by
        default). An absolute target path is used as written.
        """
        if self.target is None:
            return None
        t = self.target
        if t.startswith("/"):
            return t
        if not prefix:
            return "/" + t
        return "/" + prefix.strip("/") + "/" + t


@dataclass
class BuildFile:
    """A parsed build file."""

    path: str
    text: str
    entries: list[Entry] = field(default_factory=list)
    scripts: list[ScriptLine] = field(default_factory=list)

    def with_attr(self, name: str) -> Iterable[Entry]:
        return (e for e in self.entries if e.attr(name) is not None)

    @property
    def bootfiles(self) -> list[Entry]:
        return [e for e in self.entries if e.is_bootfile]

    @property
    def script_entries(self) -> list[Entry]:
        return [e for e in self.entries if e.is_script]

    @property
    def prefix(self) -> str:
        for e in self.entries:
            value = e.attr_value("prefix")
            if value is not None:
                return value
        return "proc/boot"


@dataclass
class Diagnostic:
    """A finding produced by a rule."""

    rule_id: str
    severity: str  # "error" | "warning" | "info"
    message: str
    span: Span
    hint: Optional[str] = None
    doc: Optional[str] = None
    file: str = ""
    #: Rule category used for grouping in reports ("structure", "boot", ...).
    category: str = ""

    def sort_key(self) -> tuple:
        return (self.span.start.line, self.span.start.col, self.rule_id)
