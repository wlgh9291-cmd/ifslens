"""QNX SDP 8.0 facts that the analyzer relies on.

Everything in this module is transcribed from the QNX SDP 8.0 documentation so
that rules and hover text quote the product's own semantics rather than a
guess. Each attribute carries the URL of the section it came from.

Sources:
  * mkifs — Utilities Reference, QNX SDP 8.0
    https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html
  * The script file — Building Embedded Systems, QNX SDP 8.0
    https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html
  * Buildfile syntax / structure — Building Embedded Systems, QNX SDP 8.0
    https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

MKIFS_DOC = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/"
    "topic/m/mkifs.html"
)
SCRIPT_DOC = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/"
    "topic/buildfiles/nto_script.html"
)
SYNTAX_DOC = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/"
    "topic/buildfiles/buildfile_syntax.html"
)


def attr_doc(name: str) -> str:
    return f"{MKIFS_DOC}#mkifs__{name}"


@dataclass(frozen=True)
class AttributeSpec:
    """What the documentation says about one mkifs attribute."""

    name: str
    kind: str  # "boolean" | "value" | "both"
    value_hint: str = ""
    summary: str = ""
    applies_to: str = "file"  # "file" | "image" | "both"
    #: Named values accepted verbatim, when the documentation lists a closed set.
    choices: tuple[str, ...] = ()

    @property
    def doc(self) -> str:
        return attr_doc(self.name)


#: The attribute table from the mkifs reference (QNX SDP 8.0).
ATTRIBUTES: dict[str, AttributeSpec] = {
    "autolink": AttributeSpec(
        "autolink", "boolean",
        summary=(
            "On by default. For a shared object, puts the file in the image under "
            "its SONAME (with version) and makes the unversioned name a symlink to it."
        ),
        applies_to="file",
    ),
    "autoso": AttributeSpec(
        "autoso", "value", "none|list|add",
        summary=(
            "Detect shared libraries needed by binaries in the image but missing from "
            "the buildfile: none (default), list, or add."
        ),
        choices=("none", "list", "add"),
    ),
    "big_pages": AttributeSpec(
        "big_pages", "boolean",
        summary=(
            "Align binaries to the largest page size from pagesizes that is not "
            "larger than the binary's text segment. Off by default."
        ),
    ),
    "bigendian": AttributeSpec(
        "bigendian", "boolean",
        summary="Byte order of the image filesystem (the bootfile normally decides).",
        applies_to="image",
    ),
    "cd": AttributeSpec(
        "cd", "value", "pathname",
        summary="Change to this host directory before opening host files.",
        applies_to="image",
    ),
    "chain": AttributeSpec(
        "chain", "value", "addr",
        summary="Address where the OS finds the next image filesystem.",
        applies_to="image",
    ),
    "cksum": AttributeSpec(
        "cksum", "value", "number",
        summary="Expected cksum of the host file; a mismatch stops the build.",
    ),
    "compress": AttributeSpec(
        "compress", "both", "+compress | compress=1|2|3",
        summary=(
            "Compress the image. Boolean form uses UCL8. Numbered form: "
            "1=ZLIB (not bootable), 2=LZO, 3=UCL8."
        ),
        applies_to="image",
    ),
    "dperms": AttributeSpec(
        "dperms", "value", "perms_spec",
        summary="Permissions for directories created in the image (default *).",
    ),
    "drop": AttributeSpec(
        "drop", "value", "[pattern[|pattern]...]",
        summary="Filenames to exclude while importing a host directory recursively.",
    ),
    "dupignore": AttributeSpec(
        "dupignore", "boolean",
        summary=(
            "Ignore duplicate target paths instead of failing. Off by default; when "
            "both entries allow duplicates the earlier one wins."
        ),
    ),
    "filter": AttributeSpec(
        "filter", "value", "filter_spec",
        summary="Run the host file through a filter program and store its stdout.",
    ),
    "followlink": AttributeSpec(
        "followlink", "boolean",
        summary="Follow host symbolic links and store the target (on by default).",
    ),
    "gid": AttributeSpec(
        "gid", "value", "number|*",
        summary="Group ID of the file in the image: a number, or * for the host value.",
    ),
    "ifs_csa": AttributeSpec(
        "ifs_csa", "value", "none|crc32c",
        summary=(
            "Inject an IFS checksum array so startup-verifier and the boot loader can "
            "verify image integrity. None by default."
        ),
        applies_to="image",
        choices=("none", "crc32c"),
    ),
    "image": AttributeSpec(
        "image", "value", "[start_addr][-end_addr][,maxsize][=totalsize][%align]",
        summary=(
            "Base address and size limits of the image. Default base is 4 MB; "
            "-end and ,maxsize are hard limits that fail the build."
        ),
        applies_to="image",
    ),
    "include": AttributeSpec(
        "include", "boolean",
        summary="Process another buildfile in place (nested includes are allowed).",
    ),
    "keeplinked": AttributeSpec(
        "keeplinked", "boolean",
        summary=(
            "Keep the linker artifact (.sym) of a relocated bootstrap binary; needed "
            "to debug startup or procnto on the target."
        ),
    ),
    "keepsection": AttributeSpec(
        "keepsection", "value", "section_list",
        summary="Sections not to strip from an ELF file (comma separated).",
    ),
    "linker": AttributeSpec(
        "linker", "value", "[linker_id_spec]linker_spec",
        summary="Linker command template used to position bootstrap binaries.",
    ),
    "module": AttributeSpec(
        "module", "value", "name",
        summary=(
            "Add an optional kernel module. contextid applies to AArch64 targets and "
            "goes just before procnto."
        ),
        applies_to="both",
    ),
    "mount": AttributeSpec(
        "mount", "value", "mountpoint",
        summary="Mountpoint of the image filesystem (default /).",
        applies_to="image",
    ),
    "mtime": AttributeSpec(
        "mtime", "value", "*|YYYY-MM-DD-HH:MM:SS",
        summary="Timestamp for files in the image (UTC, all six elements required).",
    ),
    "optional": AttributeSpec(
        "optional", "boolean",
        summary=(
            "Turn a missing host file into a warning instead of an error. Off by "
            "default and not applicable to bootstrap executables."
        ),
    ),
    "page_align": AttributeSpec(
        "page_align", "boolean",
        summary=(
            "Align a data file (or a +raw file) on a page boundary. Executables and "
            "shared objects are always page aligned."
        ),
    ),
    "pagesizes": AttributeSpec(
        "pagesizes", "value", "size[,size]...",
        summary="Page sizes the hardware supports; alignment hints for big_pages.",
        applies_to="both",
    ),
    "perms": AttributeSpec(
        "perms", "value", "octal|*|symbolic",
        summary=(
            "File permissions: a number as with chmod, * for the host value, or a "
            "symbolic mode string."
        ),
    ),
    "phys_align": AttributeSpec(
        "phys_align", "value", "size",
        summary="Physical alignment of the file; overrides the big_pages hint.",
    ),
    "physical": AttributeSpec(
        "physical", "value", "boot_spec",
        summary="Physical address of the bootstrap section.",
        applies_to="image",
    ),
    "prefix": AttributeSpec(
        "prefix", "value", "prefix_spec",
        summary="Target path prefix for relative entries (default proc/boot).",
        applies_to="image",
    ),
    "ram": AttributeSpec(
        "ram", "value", "addr_space_spec",
        summary=(
            "Address the IFS is copied to when it runs from RAM. Specify with image "
            "to build an image for ROM/FLASH."
        ),
        applies_to="image",
    ),
    "raw": AttributeSpec(
        "raw", "boolean",
        summary="Keep debug and source-version information instead of stripping it.",
    ),
    "script": AttributeSpec(
        "script", "boolean",
        summary=(
            "Process this file as a boot script after procnto initializes. Multiple "
            "scripts are concatenated in order; the first name is kept."
        ),
    ),
    "search": AttributeSpec(
        "search", "value", "path:path:...",
        summary="Host directories searched for files that are not found relative to the CWD.",
        applies_to="image",
    ),
    "sha256": AttributeSpec(
        "sha256", "value", "hex_string",
        summary="Expected SHA-256 of the host file.",
    ),
    "sha512": AttributeSpec(
        "sha512", "value", "hex_string",
        summary="Expected SHA-512 of the host file.",
    ),
    "type": AttributeSpec(
        "type", "value", "file_type",
        summary="Type of the entry in the image (for example dir or link).",
    ),
    "uid": AttributeSpec(
        "uid", "value", "number|*",
        summary="User ID of the file in the image: a number, or * for the host value.",
    ),
    "virtual": AttributeSpec(
        "virtual", "value", "[cpu_name,]bootfile_name [filter_args]",
        summary=(
            "Build a virtual address (bootable) image from a bootfile such as "
            "elf.boot or multiboot.boot. The bootfile holds startup-* first and "
            "procnto last."
        ),
        applies_to="image",
    ),
}


#: Bootfiles and the CPU types each one supports (mkifs reference, "virtual").
BOOTFILES: dict[str, tuple[tuple[str, ...], str]] = {
    "binary.boot": (
        ("aarch64le", "x86_64"),
        "Plain binary image without the jump instruction raw.boot adds.",
    ),
    "bios.boot": (("x86_64",), "Image for machines with a BIOS."),
    "elf.boot": (("aarch64le", "x86_64"), "Image that looks like an ELF executable."),
    "kpi.boot": (("x86_64",), "Image loadable by Intel's Automotive Boot Loader."),
    "multiboot.boot": (("x86_64",), "Image for a multiboot loader such as GRUB."),
    "raw.boot": (("aarch64le",), "Binary image with a leading jump to startup_vaddr."),
    "srec.boot": (("aarch64le", "x86_64"), "Image in S-record format."),
    "uefi.boot": (("x86_64",), "Image for a Unified Extensible Firmware Interface."),
}

#: CPU names that QNX SDP 8.0 ships for these bootfiles.
CPUS: tuple[str, ...] = ("aarch64le", "x86_64")

#: Commands the process manager understands itself; they need no binary in the
#: image (Building Embedded Systems, "Internal commands").
INTERNAL_SCRIPT_COMMANDS: dict[str, str] = {
    "display_msg": "Print a message followed by a newline.",
    "procmgr_symlink": "Create a link in the process manager's in-memory prefix tree (like ln -P).",
    "reopen": "Redirect stdin/stdout/stderr to a device, waiting up to wait_time seconds.",
    "waitfor": "Wait until stat() on a pathname succeeds, up to wait_time seconds.",
}

#: Script modifiers documented for boot scripts (mkifs "Script files").
SCRIPT_MODIFIERS: dict[str, str] = {
    "cpu": "Bind the program to a zero-based CPU core, or * for any core.",
    "session": "Run the program in a new session (used with esh).",
    "pri": "Run the program at the given priority.",
}

#: Shell features that boot scripts do not support (mkifs reference, Script files).
UNSUPPORTED_SHELL = {
    "|": "pipes",
    ">": "output redirection",
    "<": "input redirection",
    "&&": "conditional chaining",
    "||": "conditional chaining",
    "`": "command substitution",
    "$(": "command substitution",
    "*": "filename expansion / wildcards",
    "?": "wildcards",
    "~": "home directory expansion",
}

#: Keywords that imply branches or loops, which scripts cannot run.
UNSUPPORTED_KEYWORDS = ("if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac")

#: mkifs default values that rules use when an attribute is absent.
DEFAULT_IMAGE_BASE = 0x400000  # 4 MB
DEFAULT_IMAGE_ALIGN = 4
DEFAULT_PREFIX = "proc/boot"
DEFAULT_MOUNT = "/"

#: Known values for a few closed-set attributes.
FILE_TYPES = (
    "file",
    "dir",
    "link",
    "pdev",
    "cdev",
    "bdev",
    "symlink",
)


def parse_quantity(text: str) -> Optional[int]:
    """Parse an address/size such as ``0x400000``, ``4m`` or ``4096``.

    QNX accepts a case-insensitive ``k``, ``m`` or ``g`` suffix on addresses and
    sizes. Returns None when the text is not a plain quantity (for example when
    it contains a ``$`` variable reference).
    """

    if not text:
        return None
    t = text.strip().lower()
    mult = 1
    if t and t[-1] in "kmg":
        mult = {"k": 1024, "m": 1024**2, "g": 1024**3}[t[-1]]
        t = t[:-1]
    if not t:
        return None
    try:
        if t.startswith("0x"):
            return int(t, 16) * mult
        if not t.isdigit():
            return None
        return int(t, 10) * mult
    except ValueError:
        return None


def human_size(size: int) -> str:
    """Format a byte count the way an embedded engineer reads it."""

    if size >= 1024**3:
        return f"{size / 1024**3:.2f} GiB"
    if size >= 1024**2:
        return f"{size / 1024**2:.2f} MiB"
    if size >= 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size} B"
