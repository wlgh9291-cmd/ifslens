# Rule reference

Every rule below is written against the QNX SDP 8.0 documentation. The "source" link opens the section that defines the behavior, so a review can check the claim instead of trusting the tool.

Severities: **error** fails `ifslens lint`; **warning** is a probable defect;
**note** is information (a merge notice, an intended duplicate).

| Rule | Severity | Title |
| --- | --- | --- |
| [BLD001](#bld001) | error | Unclosed attribute group |
| [BLD002](#bld002) | error | Several attribute groups on one entry |
| [BLD003](#bld003) | error | Value attribute without a value |
| [BLD004](#bld004) | error | Invalid attribute token |
| [BLD005](#bld005) | error | Entry ends with '=' |
| [BLD006](#bld006) | error | Inline file is never closed |
| [BLD007](#bld007) | error | Inline contents on the brace line |
| [BLD008](#bld008) | warning | Boot script not found |
| [BLD009](#bld009) | warning | Comment without a leading space |
| [BLD010](#bld010) | error | Unknown attribute |
| [BLD011](#bld011) | error | Attribute used with the wrong form |
| [BLD012](#bld012) | warning | Attribute set twice in one group |
| [BOOT001](#boot001) | warning | No bootfile entry |
| [BOOT002](#boot002) | error | More than one bootfile |
| [BOOT003](#boot003) | error | Bootfile does not start with startup-* |
| [BOOT004](#boot004) | error | Bootfile has no procnto |
| [BOOT005](#boot005) | error | Bootfile does not end with procnto |
| [BOOT006](#boot006) | warning | Bootfile CPU type not given |
| [BOOT007](#boot007) | error | Bootfile does not support this CPU |
| [BOOT008](#boot008) | warning | Unrecognized bootfile name |
| [BOOT009](#boot009) | error | Empty bootfile |
| [SCR001](#scr001) | error | Shell feature not supported in a boot script |
| [SCR002](#scr002) | warning | Script command not in the image |
| [SCR003](#scr003) | info | Several +script entries merge |
| [SCR004](#scr004) | warning | +script entry has no contents |
| [SCR005](#scr005) | warning | Unknown script modifier |
| [IMG001](#img001) | error | Image exceeds its end address |
| [IMG002](#img002) | error | Image exceeds maxsize |
| [IMG003](#img003) | warning | Both -end and ,maxsize are set |
| [IMG004](#img004) | warning | Large image at the default 4 MB base |
| [IMG005](#img005) | warning | Image alignment is not a power of two |
| [IMG006](#img006) | warning | Image base is not aligned |
| [IMG007](#img007) | error | Unparsable image= value |
| [OWN001](#own001) | error | Invalid permission value |
| [OWN002](#own002) | error | Owner id is not a number |
| [OWN003](#own003) | warning | Unrecognized file type |
| [OWN004](#own004) | error | Link entry without a source |
| [OWN005](#own005) | error | Malformed mtime |
| [DUP001](#dup001) | error | Duplicate target path |
| [DUP002](#dup002) | info | Duplicate target path ignored |

## Build file structure

### BLD001 — Unclosed attribute group

**Severity:** error

An attribute list opened with '[' never closes. mkifs cannot parse the line.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Buildfiles>

### BLD002 — Several attribute groups on one entry

**Severity:** error

mkifs applies the first bracket group only and reads the remaining groups as part of the file name, so the attributes silently do nothing.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html#buildfile_syntax__attributes>

### BLD003 — Value attribute without a value

**Severity:** error

A value attribute such as perms= has nothing after '='.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Buildfiles>

### BLD004 — Invalid attribute token

**Severity:** error

A token in the attribute group is neither '+name', '-name' nor 'name=value'.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Buildfiles>

### BLD005 — Entry ends with '='

**Severity:** error

target = needs a host path or an inline body after the equals sign.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__path_syntax>

### BLD006 — Inline file is never closed

**Severity:** error

An inline body opened with '{' has no closing '}' line.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__path_syntax>

### BLD007 — Inline contents on the brace line

**Severity:** error

Inline file contents must start on the line after '{'; mkifs does not accept text beside the braces.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__path_syntax>

### BLD008 — Boot script not found

**Severity:** warning

The host file referenced with +script was not found, so its commands could not be analyzed. This is a limitation of the analysis, not necessarily of the build.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html>

### BLD009 — Comment without a leading space

**Severity:** warning

mkifs requires a space before '#'. Without it the comment becomes part of the file name or attribute value.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Buildfiles>

### BLD010 — Unknown attribute

**Severity:** error

The attribute name is not in the QNX SDP 8.0 mkifs attribute table, which is usually a typo such as [perm=0644] instead of [perms=0644].

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Attributes>

### BLD011 — Attribute used with the wrong form

**Severity:** error

A boolean attribute was given a value, or a value attribute was written as ±name. mkifs rejects the line.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Attributes>

### BLD012 — Attribute set twice in one group

**Severity:** warning

The same attribute appears twice in one bracket group. Later values win, which is usually not what the author meant.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__Attributes>

## Boot section

### BOOT001 — No bootfile entry

**Severity:** warning

No entry carries the virtual= attribute, so mkifs would build a plain image, not a bootable one. Fine for a data-only IFS, wrong for a boot image.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT002 — More than one bootfile

**Severity:** error

Only one entry may carry virtual=; a build file describes one bootable image.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT003 — Bootfile does not start with startup-*

**Severity:** error

The first executable in the bootfile must be the QNX startup program for the target. If it is not, the image cannot start the kernel.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_bootstrap.html>

### BOOT004 — Bootfile has no procnto

**Severity:** error

The bootfile must end with procnto (the kernel and process manager). Its PATH and LD_LIBRARY_PATH initialize _CS_PATH and _CS_LIBPATH.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT005 — Bootfile does not end with procnto

**Severity:** error

Entries after procnto are not part of the bootstrap system, so the bootfile does not end where the documentation says it must.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT006 — Bootfile CPU type not given

**Severity:** warning

Without a CPU name mkifs falls back to PROCESSOR (or x86_64), so the same build file produces different images on different hosts.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT007 — Bootfile does not support this CPU

**Severity:** error

The named bootfile is only available for some CPU types, for example multiboot.boot and bios.boot are x86_64 only while raw.boot is aarch64le only.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT008 — Unrecognized bootfile name

**Severity:** warning

The bootfile is not one of the standard QNX SDP 8.0 bootfiles. A board-specific bootfile may be legitimate; a typo is more common.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

### BOOT009 — Empty bootfile

**Severity:** error

The bootfile has no lines, so the image has nothing to start.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual>

## Boot script

### SCR001 — Shell feature not supported in a boot script

**Severity:** error

Boot scripts are parsed by mkifs and run by procnto. They support neither pipes, redirection, branches, loops, subshells nor wildcards, so the line does not do what it looks like it does.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html>

### SCR002 — Script command not in the image

**Severity:** warning

A command's executable must be in the image, or on a filesystem mounted earlier in the script. Otherwise Process Manager reports the command as unavailable and the rest of the boot sequence may not run.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html>

### SCR003 — Several +script entries merge

**Severity:** info

Multiple +script files are concatenated in build file order into a single file named after the first one. Keeping one script is easier to reason about.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__script>

### SCR004 — +script entry has no contents

**Severity:** warning

The entry is marked as a boot script but has no lines or an empty body.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__script>

### SCR005 — Unknown script modifier

**Severity:** warning

The modifier is not one of the documented boot script modifiers.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__ScriptFiles>

## Image layout and budget

### IMG001 — Image exceeds its end address

**Severity:** error

The estimated image size does not fit between the start address and the end address given in image=. mkifs fails the build in this case.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG002 — Image exceeds maxsize

**Severity:** error

The estimated image size is larger than the maxsize given in image=, which mkifs treats as a build error.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG003 — Both -end and ,maxsize are set

**Severity:** warning

An end address and a maximum size describe the same limit twice. Two limits drift apart as soon as one of them changes.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG004 — Large image at the default 4 MB base

**Severity:** warning

At the default base of 4 MB a large compressed image can overlap itself when it is decompressed. QNX suggests [image=0x1400000] (20 MB) as a safer base.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG005 — Image alignment is not a power of two

**Severity:** warning

The %align value pads the image to a multiple of the given number; anything other than a power of two is almost always a mistake.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG006 — Image base is not aligned

**Severity:** warning

The image start address is not a multiple of the image alignment.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

### IMG007 — Unparsable image= value

**Severity:** error

The image= value does not follow [start_addr][-end_addr][,maxsize][=totalsize][%align].

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image>

## Ownership, permissions, and file types

### OWN001 — Invalid permission value

**Severity:** error

perms= takes an octal number as with chmod, '*', or a symbolic mode string. '0o644' or 'rw-r--r--' are rejected by mkifs.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__perms>

### OWN002 — Owner id is not a number

**Severity:** error

uid= and gid= take a numeric id or '*'. User and group names are not resolved by mkifs, so 'root' fails or becomes 0 by accident.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__uid>

### OWN003 — Unrecognized file type

**Severity:** warning

type= names a file type that is not one of the documented values.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__type>

### OWN004 — Link entry without a source

**Severity:** error

A link entry needs 'target = source', for example [type=link] libc.so=libc.so.2.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__type>

### OWN005 — Malformed mtime

**Severity:** error

mtime= takes '*' or a full ISO8601-style stamp YYYY-MM-DD-HH:MM:SS in UTC.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__mtime>

## Duplicate entries

### DUP001 — Duplicate target path

**Severity:** error

Two entries write the same path and duplicates are not allowed, so mkifs stops with an error. Enable +dupignore deliberately if the override is intended.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__dupignore>

### DUP002 — Duplicate target path ignored

**Severity:** info

Both entries allow duplicates: the earlier entry is the one in the image.

Source: <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__dupignore>

## mkifs attributes

IFS Lens knows the full QNX SDP 8.0 attribute table. An attribute that is not here is reported as BLD010, with a suggestion when the name is a near miss for a real one.

| Attribute | Form | Applies to | What it does |
| --- | --- | --- | --- |
| [`autolink`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__autolink) | `±name` | file | On by default. For a shared object, puts the file in the image under its SONAME (with version) and makes the unversioned name a symlink to it. |
| [`autoso`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__autoso) | `name=value` none|list|add | file | Detect shared libraries needed by binaries in the image but missing from the buildfile: none (default), list, or add. |
| [`big_pages`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__big_pages) | `±name` | file | Align binaries to the largest page size from pagesizes that is not larger than the binary's text segment. Off by default. |
| [`bigendian`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__bigendian) | `±name` | image | Byte order of the image filesystem (the bootfile normally decides). |
| [`cd`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__cd) | `name=value` pathname | image | Change to this host directory before opening host files. |
| [`chain`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__chain) | `name=value` addr | image | Address where the OS finds the next image filesystem. |
| [`cksum`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__cksum) | `name=value` number | file | Expected cksum of the host file; a mismatch stops the build. |
| [`compress`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__compress) | `±name` / `name=value` +compress | compress=1|2|3 | image | Compress the image. Boolean form uses UCL8. Numbered form: 1=ZLIB (not bootable), 2=LZO, 3=UCL8. |
| [`dperms`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__dperms) | `name=value` perms_spec | file | Permissions for directories created in the image (default *). |
| [`drop`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__drop) | `name=value` [pattern[|pattern]...] | file | Filenames to exclude while importing a host directory recursively. |
| [`dupignore`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__dupignore) | `±name` | file | Ignore duplicate target paths instead of failing. Off by default; when both entries allow duplicates the earlier one wins. |
| [`filter`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__filter) | `name=value` filter_spec | file | Run the host file through a filter program and store its stdout. |
| [`followlink`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__followlink) | `±name` | file | Follow host symbolic links and store the target (on by default). |
| [`gid`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__gid) | `name=value` number|* | file | Group ID of the file in the image: a number, or * for the host value. |
| [`ifs_csa`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__ifs_csa) | `name=value` none|crc32c | image | Inject an IFS checksum array so startup-verifier and the boot loader can verify image integrity. None by default. |
| [`image`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__image) | `name=value` [start_addr][-end_addr][,maxsize][=totalsize][%align] | image | Base address and size limits of the image. Default base is 4 MB; -end and ,maxsize are hard limits that fail the build. |
| [`include`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__include) | `±name` | file | Process another buildfile in place (nested includes are allowed). |
| [`keeplinked`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__keeplinked) | `±name` | file | Keep the linker artifact (.sym) of a relocated bootstrap binary; needed to debug startup or procnto on the target. |
| [`keepsection`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__keepsection) | `name=value` section_list | file | Sections not to strip from an ELF file (comma separated). |
| [`linker`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__linker) | `name=value` [linker_id_spec]linker_spec | file | Linker command template used to position bootstrap binaries. |
| [`module`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__module) | `name=value` name | both | Add an optional kernel module. contextid applies to AArch64 targets and goes just before procnto. |
| [`mount`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__mount) | `name=value` mountpoint | image | Mountpoint of the image filesystem (default /). |
| [`mtime`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__mtime) | `name=value` *|YYYY-MM-DD-HH:MM:SS | file | Timestamp for files in the image (UTC, all six elements required). |
| [`optional`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__optional) | `±name` | file | Turn a missing host file into a warning instead of an error. Off by default and not applicable to bootstrap executables. |
| [`page_align`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__page_align) | `±name` | file | Align a data file (or a +raw file) on a page boundary. Executables and shared objects are always page aligned. |
| [`pagesizes`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__pagesizes) | `name=value` size[,size]... | both | Page sizes the hardware supports; alignment hints for big_pages. |
| [`perms`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__perms) | `name=value` octal|*|symbolic | file | File permissions: a number as with chmod, * for the host value, or a symbolic mode string. |
| [`phys_align`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__phys_align) | `name=value` size | file | Physical alignment of the file; overrides the big_pages hint. |
| [`physical`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__physical) | `name=value` boot_spec | image | Physical address of the bootstrap section. |
| [`prefix`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__prefix) | `name=value` prefix_spec | image | Target path prefix for relative entries (default proc/boot). |
| [`ram`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__ram) | `name=value` addr_space_spec | image | Address the IFS is copied to when it runs from RAM. Specify with image to build an image for ROM/FLASH. |
| [`raw`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__raw) | `±name` | file | Keep debug and source-version information instead of stripping it. |
| [`script`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__script) | `±name` | file | Process this file as a boot script after procnto initializes. Multiple scripts are concatenated in order; the first name is kept. |
| [`search`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__search) | `name=value` path:path:... | image | Host directories searched for files that are not found relative to the CWD. |
| [`sha256`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__sha256) | `name=value` hex_string | file | Expected SHA-256 of the host file. |
| [`sha512`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__sha512) | `name=value` hex_string | file | Expected SHA-512 of the host file. |
| [`type`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__type) | `name=value` file_type | file | Type of the entry in the image (for example dir or link). |
| [`uid`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__uid) | `name=value` number|* | file | User ID of the file in the image: a number, or * for the host value. |
| [`virtual`](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html#mkifs__virtual) | `name=value` [cpu_name,]bootfile_name [filter_args] | image | Build a virtual address (bootable) image from a bootfile such as elf.boot or multiboot.boot. The bootfile holds startup-* first and procnto last. |

