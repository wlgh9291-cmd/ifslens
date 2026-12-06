"""Image size estimation for a build file.

mkifs knows the exact size of every file it puts into an image. A static
analyzer does not have a QNX host tree, so this module estimates:

* inline files: exact, because their bytes are in the build file;
* host files: the size on disk when the file can be found (``--root`` pointing
  at a QNX_TARGET-like tree, or a directory next to the build file);
* everything else: reported as *unknown* rather than guessed.

Unknown files are never silently counted as zero: the report says how many
entries it could not size, and budget rules degrade from error to warning when
unknowns could change the answer.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from .model import BuildFile, Entry
from .spec import DEFAULT_IMAGE_ALIGN, DEFAULT_IMAGE_BASE, parse_quantity


@dataclass
class ImageLimits:
    """Parsed value of the image= attribute."""

    start: Optional[int] = None
    end: Optional[int] = None
    maxsize: Optional[int] = None
    totalsize: Optional[int] = None
    align: Optional[int] = None
    raw: str = ""
    parsed: bool = True

    @property
    def effective_start(self) -> int:
        return self.start if self.start is not None else DEFAULT_IMAGE_BASE

    @property
    def effective_align(self) -> int:
        return self.align if self.align is not None else DEFAULT_IMAGE_ALIGN

    @property
    def capacity(self) -> Optional[int]:
        """Bytes available between start and end, when an end address is given."""

        if self.end is None:
            return None
        return max(self.end - self.effective_start, 0)


@dataclass
class Item:
    """One file in the estimated image."""

    index: int
    target: str
    source: str
    size: Optional[int]
    kind: str  # "inline" | "host" | "link" | "dir" | "unknown"
    line: int

    @property
    def known(self) -> bool:
        return self.size is not None


@dataclass
class Layout:
    items: list[Item] = field(default_factory=list)
    unknown: int = 0
    image: Optional[ImageLimits] = None
    prefix: str = "proc/boot"
    mount: str = "/"
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(i.size for i in self.items if i.size is not None)

    @property
    def complete(self) -> bool:
        return self.unknown == 0

    def by_directory(self) -> dict[str, list[Item]]:
        groups: dict[str, list[Item]] = {}
        for item in self.items:
            directory = os.path.dirname(item.target) or "/"
            groups.setdefault(directory, []).append(item)
        return groups


IMAGE_RE = re.compile(
    r"^(?P<start>[^-=,%]*)(?:-(?P<end>[^-=,%]*))?(?:,(?P<max>[^=,%]*))?"
    r"(?:=(?P<total>[^,%]*))?(?:%(?P<align>[^=,%]*))?$"
)


def parse_image(value: str) -> ImageLimits:
    """Parse ``[start_addr][-end_addr][,maxsize][=totalsize][%align]``."""

    limits = ImageLimits(raw=value)
    if value is None:
        return limits
    m = IMAGE_RE.match(value.strip())
    if not m:
        limits.parsed = False
        return limits

    def q(part: Optional[str]) -> Optional[int]:
        if part is None or part.strip() == "":
            return None
        return parse_quantity(part)

    start = q(m.group("start"))
    end = q(m.group("end"))
    maxsize = q(m.group("max"))
    total = q(m.group("total"))
    align = q(m.group("align"))

    # A non-empty text that did not parse as a quantity means the value is bad.
    for part, parsed in ((m.group("start"), start), (m.group("end"), end),
                         (m.group("max"), maxsize), (m.group("total"), total),
                         (m.group("align"), align)):
        if part and part.strip() and parsed is None:
            limits.parsed = False

    limits.start, limits.end = start, end
    limits.maxsize, limits.totalsize = maxsize, total
    limits.align = align
    return limits


def _load_sizes(path: Optional[str]) -> dict[str, int]:
    if not path:
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    result: dict[str, int] = {}
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, int):
                result[str(key)] = value
            elif isinstance(value, dict) and isinstance(value.get("size"), int):
                result[str(key)] = int(value["size"])
    return result


def _candidate_paths(entry: Entry, buildfile: BuildFile, root: Optional[str]) -> list[str]:
    """Places to look for the host file of an entry, in mkifs order."""

    host = entry.host or entry.target or ""
    host = host.strip()
    if not host:
        return []
    candidates: list[str] = []
    if os.path.isabs(host):
        candidates.append(host)
    else:
        base = os.path.dirname(os.path.abspath(buildfile.path))
        candidates.append(os.path.join(base, host))
        candidates.append(os.path.join(os.getcwd(), host))
        for e in buildfile.entries:
            search = e.attr_value("search")
            if search:
                for part in search.split(":"):
                    part = part.strip()
                    if part:
                        candidates.append(os.path.join(part, host))
    if root:
        for e in buildfile.entries:
            cd = e.attr_value("cd")
            if cd:
                candidates.append(os.path.join(root, cd, host))
        candidates.append(os.path.join(root, host))
        # A QNX_TARGET-style tree: <root>/<cpu>/{bin,sbin,lib,usr/bin,...}
        for cpu in ("aarch64le", "x86_64"):
            for sub in ("bin", "sbin", "usr/bin", "usr/sbin", "lib", "lib/dll", "usr/lib"):
                candidates.append(os.path.join(root, cpu, sub, host))
    return candidates


def analyze(
    buildfile: BuildFile,
    root: Optional[str] = None,
    sizes_path: Optional[str] = None,
) -> Layout:
    """Estimate the image contents of a build file."""

    sizes = _load_sizes(sizes_path)
    layout = Layout(prefix=buildfile.prefix)

    for e in buildfile.entries:
        mount = e.attr_value("mount")
        if mount:
            layout.mount = mount
        if e.attr_value("image") is not None:
            layout.image = parse_image(e.attr_value("image") or "")

    for idx, entry in enumerate(buildfile.entries):
        if entry.attributes_only or entry.target is None:
            continue
        ftype = entry.file_type
        target = entry.effective_target(layout.prefix) or entry.target
        if ftype == "dir":
            layout.items.append(
                Item(idx, target, entry.host or "", 0, "dir", entry.span.line)
            )
            continue
        if ftype == "link" or entry.host:
            if ftype == "link":
                layout.items.append(
                    Item(idx, target, entry.host or "", 0, "link", entry.span.line)
                )
                continue

        if entry.inline is not None:
            layout.items.append(
                Item(idx, target, "<inline>", entry.inline.size_bytes, "inline", entry.span.line)
            )
            continue

        size: Optional[int] = None
        lookup_keys = [target, os.path.basename(target), entry.host or "", os.path.basename(entry.host or "")]
        for key in lookup_keys:
            if key and key in sizes:
                size = sizes[key]
                break
        if size is None:
            for candidate in _candidate_paths(entry, buildfile, root):
                try:
                    if os.path.isfile(candidate):
                        size = os.path.getsize(candidate)
                        break
                except OSError:
                    continue
        if size is None:
            layout.unknown += 1
            layout.items.append(
                Item(idx, target, entry.host or entry.target or "", None, "unknown", entry.span.line)
            )
        else:
            layout.items.append(
                Item(idx, target, entry.host or entry.target or "", size, "host", entry.span.line)
            )

    if layout.unknown:
        layout.notes.append(
            f"{layout.unknown} file(s) could not be sized on this host; totals are a lower bound"
        )
    return layout
