# Design notes

## The problem shape

An `mkifs` build file is small (tens of lines usually) and has an outsized
effect: it decides what exists before the first filesystem mounts. The failure
modes are lopsided — most mistakes are silent at build time and loud on the
target:

* a second `[attribute]` group is not a syntax error; it becomes part of a file
  name, so the image is missing a file and the boot script's first `devc-*` never
  appears;
* a pipe in a boot script is not an error; the script simply does not pipe;
* the bootfile order is not validated against the board; the board stops;
* `image=` limits are hard errors, but only after the whole image is assembled.

A static analyzer can catch all of these from the text alone, if it reads the
build file with mkifs' grammar rather than a generic shell/INI approximation.
That is the whole design premise.

## Pipeline

```
text ──parser──▶ BuildFile (entries, inline bodies, script lines)
                   │            │
                   │            └──budget──▶ Layout (items, sizes, image=)
                   │
                   └──rules.check──▶ [Diagnostic] × 40
                                        │
             report/text · report/json_out · report/sarif · report/html
             lsp/server (diagnostics, hover, completion over stdio)
```

* `parser.py` keeps a source position on every attribute and entry, so a
  finding can underline the exact token. Inline bodies are copied byte for byte
  (mkifs copies them verbatim, including `#` lines, which are *not* comments
  inside a body).
* `spec.py` is the product knowledge: the full mkifs attribute table, the
  bootfile × CPU matrix from the `virtual` reference, the four internal script
  commands, and the "no pipes/redirection/branches" rule for boot scripts.
  Everything there carries a documentation URL, and rules quote those URLs.
* `budget.py` estimates rather than guesses. Inline sizes are exact. Host files
  are sized from `--root` (a `QNX_TARGET`-like tree) or `--sizes` (a JSON map).
  Unknown files are counted as unknown, and budget rules become warnings when
  unknowns could change the answer.
* `rules/` is a flat list of checks over the model. Every rule has an id, a
  default severity, a category, a hint, and a documentation anchor, and
  `docs/rules.md` is generated from that catalog so the code and the reference
  cannot drift.

## Severity policy

* **error** — mkifs will fail, or the image cannot do what the file says. `lint`
  exits 1.
* **warning** — a probable defect that depends on context the tool cannot see
  (a host file that exists elsewhere, a board-specific bootfile, a heuristic
  command resolution).
* **note** — information: two `+script` files merge (documented behavior, easy
  to misread), an intended duplicate under `+dupignore`.

The one place the tool deliberately steps down: when a size is unknown, an
`IMG001`/`IMG002` overflow is a warning, with the number of unsized files in the
message. Reporting an error from incomplete data would train people to ignore
the rule.

## Why an LSP

The diagnostics are only useful where the file is being edited. A CLI at commit
time is cheap, but editors are where a developer types `[uid=0] [gid=0]`. The
server is deliberately dependency-free: LSP is JSON-RPC over stdio with
`Content-Length` framing, which is about 200 lines in the standard library. That
also keeps the install story honest: `pip install` on a locked-down build machine
needs no language runtime beyond Python.

Completion uses the same spec table as hover, so adding an attribute in one place
improves documentation, validation and completion together.

## Testing

57 tests, all standard-library `unittest`:

* parser: carried attributes, per-file attributes, inline bodies, CRLF, escapes,
  quoted values with spaces, comment spacing;
* rules: a clean example that must stay clean, plus at least one case per rule
  family, including the severity degradations;
* budget: exact inline math, `image=` parsing variants, sizes override;
* CLI: exit codes, JSON and SARIF shapes, directory expansion, HTML output;
* LSP: a real subprocess, real framing, a `didOpen` that must produce
  `publishDiagnostics`, a hover and a completion through the protocol.

The clean-example test is the important one: it fails if a new rule becomes
noisy on a realistic file.

Two more checks were run by hand against QNX's own documentation examples: the
Honeycomb LX2 buildfile from *Buildfile structure and contents* (0 errors, 2
warnings — both true for the excerpt, because `pipe` and `devc-serpl011` are
listed further down in the full file) and the bootfile from *The bootstrap
file*. Nothing in either example is copied into this repository; the point was
to see whether the rules hold on text the vendor wrote.

## Extending

A new rule is three steps:

1. add a `Rule` entry to `ifslens/rules/catalog.py`;
2. write a `_check_*` function that yields `_diag("NEW001", ...)`;
3. add a test and regenerate `docs/rules.md`.

Rules get the whole model, so most checks are a dozen lines.

## Limits

* No ELF inspection: `autoso` handles missing shared objects at build time, and
  re-implementing it would mean shipping an ELF parser for a different problem.
* No mount-order simulation: a script command is "available" if it is in the
  image, supplied by a directory import, or internal. Mount order is reported as
  a limitation, not guessed.
* QNX SDP 8.0 syntax is the target. QNX 7.x files mostly parse, but the
  bootfile/CPU matrix is 8.0's.
* The analyzer never invokes `mkifs`; it does not need a license, and it never
  produces a false "build succeeded".
