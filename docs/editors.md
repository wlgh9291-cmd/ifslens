# Editor setup

`ifslens lsp` speaks LSP 3.17 over stdio: full text sync, push diagnostics,
hover, and completion. It has no dependencies, so any client that can start a
process can use it.

## Neovim (built-in LSP, 0.10+)

```lua
vim.filetype.add({ extension = { build = "qnxbuild", bld = "qnxbuild" } })

vim.api.nvim_create_autocmd("FileType", {
  pattern = "qnxbuild",
  callback = function(args)
    vim.lsp.start({
      name = "ifslens",
      cmd = { "ifslens", "lsp" },
      root_dir = vim.fs.dirname(vim.fs.find({ ".git" }, { upward = true })[1]),
    }, { bufnr = args.buf })
  end,
})
```

Open a `.build` file and run `:lua vim.diagnostic.open_float()` on a finding to
read the message and the hint.

## VS Code

The server works with any generic LSP client. The smallest self-contained
extension is a `package.json` plus one file:

`package.json`

```json
{
  "name": "ifslens-vscode",
  "displayName": "IFS Lens",
  "version": "0.1.0",
  "engines": { "vscode": "^1.85.0" },
  "activationEvents": ["onLanguage:qnxbuild"],
  "main": "./extension.js",
  "contributes": {
    "languages": [{ "id": "qnxbuild", "extensions": [".build", ".bld"] }]
  },
  "dependencies": { "vscode-languageclient": "^9.0.1" }
}
```

`extension.js`

```js
const { LanguageClient, TransportKind } = require("vscode-languageclient/node");

exports.activate = (context) => {
  const server = {
    command: "ifslens",
    args: ["lsp"],
    transport: TransportKind.stdio,
  };
  const client = new LanguageClient("ifslens", "IFS Lens", server, {
    documentSelector: [{ language: "qnxbuild" }],
  });
  context.subscriptions.push(client.start());
};
```

Then run the extension from the debug view (F5) in a folder that contains a
`.build` file.

## Other editors

Anything that can run an LSP server works:

| Editor | How |
| --- | --- |
| Helix | `[[language]]` with `name = "qnxbuild"`, `language-servers = ["ifslens"]`, and `[language-server.ifslens] command = "ifslens" args = ["lsp"]` |
| Emacs | `lsp-mode` with `(lsp-register-client (make-lsp-client :new-connection (lsp-stdio-connection '("ifslens" "lsp")) :major-modes '(qnx-build-mode) :server-id 'ifslens))` |
| Sublime Text | LSP package, `clients` entry with `command: ["ifslens", "lsp"]`, `selector: "source.qnx-build"` |

## What you get

* **Diagnostics** appear on the line and column of the attribute or file
  specification, with the rule id as the code and the fix hint in the message.
  Hover the squiggle to read it.
* **Hover** on an attribute shows its form, its meaning and a link to the QNX
  SDP 8.0 reference. Hover on a file entry shows the target path, type and
  estimated size.
* **Completion** inside `[` lists attributes with their documentation;
  completion after `virtual=` offers CPU/bootfile pairs that are valid together
  (`aarch64le,elf`, `aarch64le,raw`, `aarch64le,srec`, `x86_64,elf`,
  `x86_64,multiboot`, `x86_64,uefi`, ...).

The server reads the current buffer, not the file on disk, so diagnostics update
while you type and never lag behind an unsaved edit.
