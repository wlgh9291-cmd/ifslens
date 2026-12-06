# Submission plan — QNX Global Hackathon 2026

## Submitted

| Item | Value |
| --- | --- |
| State | Submitted 2026-12-06 (Devpost shows `Submitted`, 5/5 steps) |
| Public project page | `https://devpost.com/software/ifs-lens` |
| Demo video (public YouTube) | `https://youtu.be/k5JhO_L7v58` — @simplelifekkk, 2:23, checks clean |
| Category | Developer Tooling & Host Tools |
| Story | `docs/devpost-story.md` (pasted into the Devpost "About" field) |
| Evidence | `out/devpost/` — public page, submitted screen, YouTube published + public list, report screenshots |
| Deadline | 2026-12-16 04:00 KST; editing stays open until then |
| Winners | judging 2027-01-15 → 01-29, announced around 2027-02-04 |

Note: this git checkout is under `projects/qnx-hackathon`, so repo-relative paths above
are `out/…` and `docs/…` inside it.

Working notes for the Devpost submission. Deadlines are in KST.

| Item | Value |
| --- | --- |
| Hackathon | QNX Global Hackathon 2026 (`https://qnx.devpost.com/`) |
| Registration | Done 2026-12-06 19:19 KST (working solo, hobbyist) |
| Submission deadline | 2026-12-15 14:00 ET = **2026-12-16 04:00 KST** |
| Judging | 2027-01-15 → 01-29, winners around 2027-02-04 |
| Category | **Developer Tooling & Host Tools** |
| Project | IFS Lens — static analysis, image budget and editor support for QNX 8.0 `mkifs` build files |
| Repo | `https://github.com/wlgh9291-cmd/ifslens` (public, MIT, About section) |
| Codelab | `docs/codelab.md`, published at `https://wlgh9291-cmd.github.io/ifslens/codelab.html` (the submission form has a codelab URL field for the Best Codelab bonus) |
| Demo site | `https://wlgh9291-cmd.github.io/ifslens/` — landing page, codelab, and both reports (`demo/qemu-aarch64-report.html`, `demo/broken-report.html`), all 200 OK |
| Video | `out/ifslens-demo.mp4` — 2:22, 1920×1080, 24 fps, −14.7 LUFS / −1.3 dBTP, English captions, synthesised soundtrack (no third-party music). YouTube upload still needs the owner's approval. |

## Why this category

Rules section 4 accepts "a host-based tool running on Windows, macOS, or Linux
that builds, tests, analyzes, or otherwise supports software targeting QNX 8.0".
The submission guidance adds that tools running on another OS remain eligible
when the submission shows a meaningful, QNX-specific connection in output or
functionality.

The connection here is the whole product: the tool implements the QNX 8.0
build-file grammar, the mkifs attribute table, the bootfile × CPU matrix, the
boot-script restrictions, and the `image=` address layout, and every rule links
to the documentation section it enforces. It never looks at a `.build` file for
any platform other than QNX.

## Judging criteria, mapped

| Criterion | Evidence to show |
| --- | --- |
| Technological implementation | a real parser (not regexes) with source spans; 40 rules; LSP server; SARIF; 58 tests including a live LSP session; no runtime dependencies |
| Design | one coherent product: `lint` for CI, `map` for the bring-up ticket, `lsp` for the editor, `explain` for learning; HTML report is a finished artifact, not a debug dump |
| Potential impact | BSP authors, porters, automotive integrators, students on QNX Everywhere; the failure modes it removes are the ones that cost board time, not typing time |
| Innovation & AI creativity | a natively QNX-shaped tool: it encodes the product's own semantics (bootfile order, script tokenizer, IFS address space) instead of a generic linter configuration |

## Video beat sheet (2:50)

1. **0:00–0:20 — the hook.** A build file that "works": mkifs accepts it. On the
   board, `devc-ser8250` never starts. Why: `[uid=0] [gid=0] [perms=0755]` — only
   the first group applied, so the binary is not in the image.
2. **0:20–0:50 — lint it.** `ifslens lint hello.build`. Read the findings out
   loud: BOOT007, BOOT003, BOOT005, SCR001, BLD002. Note each has a line, a
   column, a hint, and a documentation link.
3. **0:50–1:20 — fix the boot order.** Change `multiboot` → `elf`, move
   `startup-*` first and `procnto` last. Re-run; two findings left.
4. **1:20–1:40 — the script is not a shell.** Show the pipe disappearing; mention
   procnto tokenizes, so `|`, `>`, `if`, `$(...)` do not exist. Re-run: clean.
5. **1:40–2:05 — editor.** In the editor, type `[uid=0] [gid=0]` and watch the
   diagnostic appear as you type; hover `image=` and show the QNX reference;
   complete `virtual=` and pick `aarch64le,elf`.
6. **2:05–2:35 — the map.** Open the HTML report: boot chain, budget bar,
   proportional entry map, entries table. Change `maxsize` to 1k, show IMG002.
7. **2:35–2:50 — CI and close.** SARIF upload screenshot (or `--format sarif`
   output), one line on what it is for: catch it at edit time, not board time.

No personal information appears on screen: repository, terminal, editor, report.

## Description draft (Devpost "text description")

> IFS Lens is a static analyzer and image budget tool for QNX SDP 8.0 `mkifs`
> build files. It parses a build file with mkifs' own grammar — attribute groups,
> `target = host` entries, inline bodies, bootfile lines, boot scripts — and
> reports the mistakes that otherwise surface as an unhelpful build failure or a
> board that stops during boot: a bootfile whose first program is not `startup-*`
> or whose last is not `procnto`, a bootfile that does not support the target CPU,
> a pipe or an `if` in a boot script (which procnto cannot run), a script command
> that is not in the image, a second attribute group that mkifs silently turns
> into part of a file name, a duplicate target path, or an image that cannot fit
> in its `image=` window.
>
> It also estimates the image: inline bodies exactly, host files from a
> `QNX_TARGET` tree or a size map, unknown files as unknown. `ifslens map`
> renders that as a single-file HTML report with the boot chain, a budget bar and
> a proportional entry map. `ifslens lsp` brings the same rules into any editor as
> a language server (diagnostics, hover documentation for every mkifs attribute,
> completion for attributes and CPU/bootfile pairs). `ifslens lint --format sarif`
> puts the findings on a pull request.
>
> Everything is Python standard library: no runtime dependencies, no license key,
> no QNX target required. Every rule cites the QNX SDP 8.0 documentation section
> it enforces (`docs/rules.md`, `ifslens explain <RULE>`), and the codelab walks
> from a broken build file to a clean one in 15 minutes.
>
> QNX-specific evidence: `ifslens/spec.py` (attribute table, bootfile × CPU
> matrix, internal script commands), `ifslens/rules/checks.py` (`virtual`
> bootfile order, script tokenizer restrictions, `image=` address parsing),
> `ifslens/budget.py`, and the two example images in `examples/`.

## Checklist before submitting

- [x] repo public, MIT `LICENSE` at the root, license visible in the About section
- [x] `README.md` first screen states what it is and shows real output
- [x] `examples/qemu-aarch64.build` lints clean; `examples/broken.build` lints with errors
- [x] CI green on Linux, macOS, Windows (3.9, 3.12, 3.13) — ubuntu-22.04 for the 3.9 job
- [x] all 58 tests pass from a fresh clone
- [x] codelab page published and its URL goes in the submission form
- [x] video under 3:00, uploaded public to @simplelifekkk, YouTube checks clean
- [x] description mentions the QNX files that make the connection verifiable
- [x] category: Developer Tooling & Host Tools
- [x] no name, job, workplace, phone, or address in repo, video, or description
- [x] submission saved before 2026-12-16 04:00 KST, then re-opened to confirm
- [x] LICENSE trimmed to the MIT text alone so GitHub reports "MIT license" in About

## Schedule

| Date (KST) | Work |
| --- | --- |
| 12-06 (done) | register; parser, spec, 40 rules, budget, reports, LSP, 58 tests, docs |
| 12-06 (done) | repo public; CI green; codelab page and both reports on GitHub Pages; demo video cut and checked |
| 12-07 | upload the video (unlisted first), dry-run the submission form |
| 12-08 → 12-10 | polish: on real QNX build files (public BSPs) fix false positives; add a `--watch` mode if time |
| 12-11 → 12-12 | record and edit the video; upload unlisted, then public |
| 12-13 | full dry run of the submission form; check links from a logged-out browser |
| 12-14 | buffer: fix anything the dry run found |
| 12-15 | submit (target 12-15 evening KST, a day before the deadline) |

## Open questions

* Does the Best Codelab bonus stack with a category prize? The rules list them as
  separate prizes; the plan assumes the codelab is entered regardless.
* Whether to deploy a live HTML demo (Vercel) for judges. It would make the
  report clickable without cloning; the report is already self-contained, so this
  is optional and can wait until the repo is public.
* Whether to test against a public QNX 8.0 BSP build file. Valuable for
  credibility, but check the BSP's license before copying any file into the repo;
  referencing the upstream URL is always safe.
