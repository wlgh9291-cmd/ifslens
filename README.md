# IFS Lens

**Catch the QNX 8.0 image mistakes that mkifs tells you about too late.**

IFS Lens reads an `mkifs` build file the way mkifs reads it, then reports the
mistakes that otherwise reach you as an unhelpful build error, a build that
"succeeds" with attributes that were silently ignored, or a board that stops
half way through boot with no console output.

It is a host tool: plain Python 3.9+, no dependencies, no license key, and no
QNX target. Point it at a `.build` file, a folder, or a CI job.

```
$ ifslens lint images/qemu-aarch64.build images/broken.build

IFS Lens 0.1.0 — QNX 8.0 build file analysis

images/qemu-aarch64.build  clean
  estimate: 3.56 MiB in 12 entries  image=0x400000,8m%4k

images/broken.build  13 error(s), 4 warning(s), 1 note(s)
  x    22:1  BLD002  3 separate attribute groups on one entry: mkifs only applies
                     the first bracket, so the rest are read as part of the file name
           → Combine them into one group: [uid=0 gid=0 perms=0644] file
  x     7:1  BOOT003  The first bootfile executable is 'procnto-smp-instr', not startup-*
           → The first executable must be the startup program for the board.
  !     4:2  IMG005   Image alignment 3 is not a power of two
  x    13:5  SCR001   Boot scripts do not support pipes
           → mkifs tokenizes the script and procnto runs it without a shell.
  ...
```

## What it catches

| Area | Examples of what IFS Lens reports |
| --- | --- |
| **Boot section** | the first bootfile executable is not `startup-*`; `procnto` is missing or not last; `multiboot.boot` on an `aarch64le` target; two `virtual=` entries; CPU type left to `PROCESSOR` |
| **Boot script** | pipes, redirection, `if`/`for`, `$(...)`, wildcards — none of which a boot script supports; a command that is not in the image and not on a filesystem mounted before it |
| **Image layout** | an image that cannot fit before its `-end_addr` or `maxsize`; `-end` and `maxsize` set at once; a large image at the default 4 MB base, where decompression can overwrite the compressed image |
| **Ownership and types** | `[uid=root]` (mkifs wants a number); `perms=0o755`; `type=link` with no source; malformed `mtime` |
| **Structure** | `[uid=0] [gid=0] file` (only the first bracket applies); `[perm=0644]` typos with a suggestion; inline body on the brace line; a `#` comment without a space; duplicate target paths |

Every rule cites the QNX SDP 8.0 documentation section it comes from
(`docs/rules.md`, and `ifslens explain BOOT003`).

## Install

```bash
git clone https://github.com/wlgh9291-cmd/ifslens
cd ifslens
python3 -m pip install -e .
```

Or run it without installing:

```bash
python3 -m ifslens lint path/to/image.build
```

## Use it

```bash
# one file, a directory, or a glob
ifslens lint images/
ifslens lint "bsp/**/*.build"

# machine readable
ifslens lint images/ --format json
ifslens lint images/ --format sarif --output ifslens.sarif

# a self-contained HTML report with the boot chain and the image budget map
ifslens map images/qemu-aarch64.build --out report.html

# what does this rule or attribute mean?
ifslens explain SCR001
ifslens explain perms
ifslens explain --list
```

### Sizing host files

An inline file is sized exactly, because its bytes are in the build file. A host
file is sized from disk when IFS Lens can find it:

```bash
ifslens lint image.build --root "$QNX_TARGET"     # a QNX 8.0 host tree
ifslens lint image.build --sizes sizes.json      # or a path -> bytes map
```

Files that cannot be sized are reported as *unsized*, and budget rules step down
from error to warning rather than pretending the file is zero bytes.

### In the editor

`ifslens lsp` is a language server: diagnostics as you type, hover documentation
for every attribute, completion for attributes, bootfiles and CPU names.

VS Code (`settings.json`, with any generic LSP client such as
*vscode-languageclient* in an extension, or the *LSP* samples):

```json
{
  "qnx-buildfile.server": {
    "command": "ifslens",
    "args": ["lsp"],
    "filetypes": ["qnx-build"]
  }
}
```

Neovim:

```lua
vim.lsp.start({ name = "ifslens", cmd = { "ifslens", "lsp" },
  root_dir = vim.fn.getcwd() })
```

See `docs/editors.md` for a complete setup, including filetype detection for
`*.build`.

### In CI

```yaml
- uses: wlgh9291-cmd/ifslens@v0.1.0
  with:
    paths: images/
    format: sarif
    output: ifslens.sarif
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: ifslens.sarif
```

or without the action:

```yaml
- run: python -m pip install ifslens
- run: ifslens lint images/ --format sarif --output ifslens.sarif
```

## Why this tool exists

`mkifs` is strict about things that are easy to get wrong and quiet about things
that are easy to misunderstand:

* a second bracket group is not rejected — it becomes part of the file name, so
  `[uid=0] [gid=0] app` puts a file called `[gid=0]` in the image and skips the
  group's intent;
* the boot script looks like a shell script but is tokenized by mkifs and run by
  procnto, so a pipe or an `if` does not run, it just does not exist;
* the bootfile must start with `startup-*` and end with `procnto`, and a wrong
  order is discovered on the board, not at the desk;
* `image=` limits are hard build failures, and the default 4 MB base can be
  overlapped by the image's own decompression when the image is large.

Each of those is a rule here, written against the QNX SDP 8.0 documentation.

## How it is built

```
ifslens/
  parser.py      line-oriented parser: attribute groups, target=host, inline blocks,
                 escapes, carried attributes, script lines
  spec.py        the QNX 8.0 mkifs attribute table, bootfile/CPU matrix, internal
                 script commands, quantity parsing
  rules/         40 checks with ids, severities, hints and documentation links
  budget.py      image size estimation and image= limit parsing
  report/        terminal, JSON, SARIF 2.1.0, self-contained HTML
  lsp/           stdio language server (diagnostics, hover, completion)
examples/        a clean QEMU aarch64 image, a deliberately broken one, sample sizes
tests/           57 tests: parser, every rule family, budget, CLI, SARIF, LSP session
docs/            rule reference, codelab, editor setup, design notes
```

No third-party runtime dependencies: `json`, `argparse`, `shlex`, `html`,
`datetime`, and the standard library only. That keeps it usable on locked-down
build machines (including the QNX Developer Desktop) without a package index.

## Limits

* IFS Lens does not replace `mkifs`. It cannot resolve ELF dependencies (that is
  `autoso`'s job), and it does not build an image.
* Script command resolution is heuristic: a command counts as available when a
  file with that name is in the image, imported by a directory entry, or an
  internal command. Mount order is not simulated.
* Sizes of host files need `--root` or `--sizes`; without them the report says
  how many files it could not size.
* It reads QNX SDP 8.0 syntax. QNX 7.x build files mostly parse, but rules such
  as the bootfile/CPU matrix are for 8.0.

## License

MIT. QNX is a trademark of BlackBerry Limited; this project is not affiliated
with or endorsed by BlackBerry or QNX.
