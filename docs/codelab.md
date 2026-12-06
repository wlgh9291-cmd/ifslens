# Codelab: from a broken QNX 8.0 build file to a clean image, in 15 minutes

You will take a build file that "looks fine" and would fail on a board, find out
exactly why with IFS Lens, and end with a file that passes every check. Then you
will see the image budget as a picture and put the same check in CI.

**You need:** Python 3.9 or newer. No QNX license, no target hardware, no
account. If you do have QNX SDP 8.0 and QEMU installed, the last step shows how
to build and boot the result — but the tutorial does not depend on it.

---

## Step 0 — Get the tool (2 minutes)

```bash
git clone https://github.com/wlgh9291-cmd/ifslens
cd ifslens
python3 -m pip install -e .
```

Check it:

```bash
ifslens --version
# ifslens 0.1.0
```

---

## Step 1 — Look at a build file the way mkifs sees it (2 minutes)

Create a directory for the exercise and copy the starting file:

```bash
mkdir -p ~/qnx-lab && cd ~/qnx-lab
cp <path-to-ifslens>/docs/codelab/hello.build .
```

`hello.build` is a first image for QEMU's aarch64 `virt` machine. It has four
mistakes. Run the analyzer:

```bash
ifslens lint hello.build
```

```
hello.build  5 error(s), 1 warning(s), 0 note(s)
  x     6:2  BOOT007  multiboot.boot does not support aarch64le (only x86_64)
  x     7:1  BOOT003  The first bootfile executable is 'procnto-smp-instr', not startup-*
  x     8:1  BOOT005  procnto is followed by 'startup-qemu-aarch64le' in the bootfile
  !    14:5  SCR002   'ls' is not in the image, so this line cannot run
  x    14:19  SCR001   Boot scripts do not support pipes
  x    18:1  BLD002   3 separate attribute groups on one entry: mkifs only applies
                      the first bracket, so the rest are read as part of the file name
```

Six findings, each pointing at a line and each quoting the part of the QNX
documentation it comes from. Take them in order.

---

## Step 2 — Fix the bootfile (3 minutes)

The bootfile is the `[virtual=...]` block: the programs the kernel loads before
any filesystem exists.

**Problem 1 — wrong bootfile for the CPU.** `multiboot.boot` is an x86_64
bootfile; an `aarch64le` image needs `elf.boot` (or `raw.boot`, or `srec.boot`).
Change:

```diff
-[virtual=aarch64le,multiboot] .boot = {
+[virtual=aarch64le,elf] .boot = {
```

**Problem 2 and 3 — wrong order.** The first executable must be the board's
`startup-*` program, and the last must be `procnto`. Swap them:

```diff
 [virtual=aarch64le,elf] .boot = {
-    procnto-smp-instr
     startup-qemu-aarch64le -v
+    procnto-smp-instr
 }
```

Why it matters: `procnto` is the kernel and process manager. It runs the boot
script after it has initialized, and its `PATH` and `LD_LIBRARY_PATH` become the
image's `_CS_PATH` and `_CS_LIBPATH`. Anything listed after it is not part of the
bootstrap system.

Run it again:

```bash
ifslens lint hello.build
```

```
hello.build  2 error(s), 1 warning(s), 0 note(s)
  !    14:5  SCR002   'ls' is not in the image, so this line cannot run
  x    14:19  SCR001   Boot scripts do not support pipes
  x    18:1  BLD002   3 separate attribute groups on one entry ...
```

---

## Step 3 — Fix the boot script (3 minutes)

A boot script is not a shell script. mkifs tokenizes it, store only the parsed
commands in the image, and procnto runs them without a shell. There are no
pipes, no redirection, no `if`, no loops, no `$(...)`, no wildcards.

Line 14 uses a pipe:

```
ls /proc/boot | wc -l
```

It would not print a count. It would simply not work. Two honest fixes: do the
counting in a program you ship, or drop the line. For this image, drop it:

```diff
     devc-ser8250 -e -b115200 -c8000000^2,0 &
     reopen /dev/ser1
-    ls /proc/boot | wc -l
     display_msg "hello from QNX"
```

That also removes the `SCR002` warning: `ls` was never in the image, so the line
could not have run even without the pipe. IFS Lens checks every script command
against the image's files and against the four commands procnto understands
itself (`display_msg`, `procmgr_symlink`, `reopen`, `waitfor`).

```bash
ifslens lint hello.build
```

```
hello.build  1 error(s), 0 warning(s), 0 note(s)
  x    18:1  BLD002   3 separate attribute groups on one entry ...
```

---

## Step 4 — Fix the attributes (2 minutes)

Line 18 writes three bracket groups on one line:

```
[uid=0] [gid=0] [perms=0755] devc-ser8250
```

mkifs applies the **first** group and reads the rest as the file name. The image
would get a file called `[gid=0]`, and `devc-ser8250` would be missing — a boot
that starts a serial driver which is not there. Combine the attributes into one
group:

```diff
-[uid=0] [gid=0] [perms=0755] devc-ser8250
+[uid=0 gid=0 perms=0755] devc-ser8250
```

```bash
ifslens lint hello.build
```

```
hello.build  clean
  estimate: 151 B in 4 entries, 2 unsized  image=0x400000,8m

total: 1 file(s), 0 error(s), 0 warning(s), 0 note(s)
```

The finished file is also in `docs/codelab/hello.fixed.build` if you want to
compare.

---

## Step 5 — See the image, not just the errors (3 minutes)

Errors are half of the story. The other half is whether the image fits and what
is inside it. Inline files are sized exactly (their bytes are in the build file);
host files need a QNX host tree or a size map:

```bash
ifslens map hello.build --sizes <path-to-ifslens>/examples/qemu-aarch64.sizes.json \
  --out hello.html
```

Open `hello.html`. You get:

* the **boot chain**, in order, so a startup program or kernel in the wrong place
  is visible at a glance;
* the **image budget**: estimated payload against the `image=` limit, and a
  proportional map of every entry;
* the **entry table** with target path, source, size, kind, and line;
* the **findings**, each linked to its documentation.

Now try the budget rule on purpose. In `hello.build`, set a limit that the image
cannot meet:

```diff
-[image=0x400000,8m]
+[image=0x400000,1k]
```

```bash
ifslens lint hello.build --sizes <path-to-ifslens>/examples/qemu-aarch64.sizes.json
```

```
x    1:1  IMG002  Estimated image 100.4 KiB exceeds maxsize 1.0 KiB
```

That is the same check mkifs makes, moved from build time to edit time.

---

## Step 6 — Keep it caught (2 minutes)

**In the editor.** `ifslens lsp` is a language server. With any LSP client, a
`.build` file gets diagnostics as you type, hover documentation for every mkifs
attribute, and completion for attributes, bootfiles and CPU names:

```json
{ "command": "ifslens", "args": ["lsp"], "filetypes": ["qnx-build"] }
```

**In CI.** Emit SARIF and let GitHub put the findings on the pull request:

```yaml
- run: python -m pip install ifslens
- run: ifslens lint images/ --format sarif --output ifslens.sarif
- uses: github/codeql-action/upload-sarif@v3
  with: { sarif_file: ifslens.sarif }
```

---

## Step 7 (optional) — Build it for real

With QNX SDP 8.0 (free for non-commercial use through
[QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere))
and QEMU installed:

```bash
source ~/qnx800/qnxsdp-env.sh
mkifs -v hello.build hello.ifs
qemu-system-aarch64 -M virt -cpu cortex-a57 -m 1G -kernel hello.ifs \
  -serial stdio -display none
```

After the startup banner and the QNX welcome message, the script runs
`devc-ser8250`, reopens the console on it, and prints:

```
hello from QNX
```

`mkifs` would also have accepted the broken file in Step 1 — it fails later, or
not at all, depending on which group and which order it hit. That gap is what
the codelab closed.

---

## What you learned

| The mistake | What mkifs does | The rule |
| --- | --- | --- |
| `multiboot` bootfile on aarch64 | cannot start the target | BOOT007 |
| first bootfile line not `startup-*` | kernel never starts | BOOT003 |
| `procnto` not last | entries after it are not bootstrap | BOOT005 |
| pipe in a boot script | tokenized away; nothing pipes | SCR001 |
| command not in the image | process manager cannot run it | SCR002 |
| `[a] [b] file` | only the first group applies | BLD002 |
| image larger than `maxsize` | build fails | IMG002 |

Every rule with its documentation link: [`docs/rules.md`](rules.md). To read one
in the terminal:

```bash
ifslens explain IMG002
ifslens explain --list
```

## Where to go next

* Port an existing BSP build file: run `ifslens lint bsp/**/*.build` and start
  with the errors that touch the bootfile.
* Add the tool to a board bring-up checklist; the boot chain and the budget map
  belong in the bring-up ticket.
* Read the QNX side: [mkifs](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html),
  [The script file](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html),
  [Buildfile syntax](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html).
