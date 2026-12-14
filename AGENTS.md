> `dot` is a macOS dotfiles and workstation bootstrap repository. [`scripts/setup.sh`](scripts/setup.sh) reads local ignored [`setup.env`](setup.env.example), installs selected Homebrew layers, links shared config, and renders machine-local config into `$HOME` for shell, editor, terminal, system, and AI-agent tooling.

## 1. Documentation

- Bootstrap and symlink orchestration: [`scripts/setup.sh`](scripts/setup.sh)
- Managed file inventory (links, rendered templates, retired paths): [`scripts/lib/targets.sh`](scripts/lib/targets.sh)
- Fresh-machine setup and cross-machine update runbook: [`SETUP.md`](SETUP.md)
- Package inventory: [`homebrew/Brewfile.primary`](homebrew/Brewfile.primary) (shared baseline) and [`homebrew/Brewfile.personal`](homebrew/Brewfile.personal) (personal additions)
- Local templates: [`setup.env.example`](setup.env.example), [`shell/zsh/zshrc.local.example`](shell/zsh/zshrc.local.example), [`shell/fish/local.fish.example`](shell/fish/local.fish.example)
- Agent policy, host settings templates, and skills: [`agents/AGENTS.md`](agents/AGENTS.md) and [`agents/`](agents/)
- Agent browser defaults: [`terminal/agent-browser.json.template`](terminal/agent-browser.json.template), [`terminal/agent-browser.chrome.json`](terminal/agent-browser.chrome.json), [`system/launchagents/com.u29dc.dia-cdp.plist.template`](system/launchagents/com.u29dc.dia-cdp.plist.template)
- Shared quality tooling: [`package.json`](package.json), [`bunfig.toml`](bunfig.toml), [`tsconfig.json`](tsconfig.json), [`commitlint.config.js`](commitlint.config.js), [`lint-staged.config.js`](lint-staged.config.js)

## 2. Repository Structure

```text
.
├── agents/                  global agent contract, host config templates, and skills
├── shell/                   zsh and fish config, split by shell
├── terminal/                CLI, terminal emulator (Ghostty, Rex), and bin wrappers
├── editor/                  Zed settings and keymaps
├── system/                  git, launchagent, karabiner, and 1Password config
├── homebrew/                additive package and cask layers
├── macos/                   macOS preference script
├── scripts/                 bootstrap, agent sync, and doctor scripts
└── tests/                   isolated Python unittest suite
```

- Edit files in this repository, not symlink targets under `$HOME`.
- `shell/`, `terminal/`, `editor/`, `system/`, and `macos/` map onto destinations under `~/.config`, `~/.ssh`, `~/Library/Application Support`, and `$HOME`.
- `agents/` is managed by setup: it links the global contract, merges shared host settings into local config files, and reconciles shared skills/plugins.
- Machine-sensitive configs (Git identity, SSH signing/allowed signers, 1Password agent, SSH config, Dia LaunchAgent) are templates rendered from ignored `setup.env`.

## 3. Commands

Fresh machine setup lives in [`SETUP.md`](SETUP.md). Day-to-day maintenance and runtime commands:

- `bun install` - install repo-local tooling and husky hooks
- `bun run doctor` - run read-only dotfiles structure, drift, and privacy checks
- `bun run util:check` - run Bun formatting, Oxlint, shfmt, ShellCheck, Zsh, Fish and tests. Formatting writes fixes.
- `bun run util:test` - run the isolated Python unittest suite only
- `bun run util:lint:shell`, `bun run util:lint:zsh`, `bun run util:lint:fish` - targeted shell lint and parse checks
- `/bin/bash scripts/plugins.sh [--dry-run]` - reconcile agent links, settings, plugins, and skills without running Homebrew or system setup
- `agent-browser` / `agent-browser-dia` / `agent-browser-chrome` - browser automation against the managed Dia CDP endpoint (`127.0.0.1:9222`) or Chrome `Default`
- `agent-browser-dia-on` / `agent-browser-dia-off` / `agent-browser-dia-status` - start, unload, or inspect the managed Dia CDP LaunchAgent

## 4. Architecture

- [`scripts/setup.sh`](scripts/setup.sh) orchestrates setup using single-purpose libraries under [`scripts/lib/`](scripts/lib/). Every bootstrap script must run under macOS system Bash 3.2.
- [`scripts/lib/targets.sh`](scripts/lib/targets.sh) is the single inventory of linked, rendered, and retired files shared by `setup.sh` and `doctor.sh`. Add new managed files there instead of one-off `link_file` calls. Executables in `terminal/bin/` link into `~/.local/bin` automatically (names starting with `_` or `.` are skipped).
- Root `bunfig.toml` sets shared Bun defaults. [Oxlint](oxlint.config.js) reads its lint rules on Bun versions without native linting. Other repositories still extend `biome.json` and `tsconfig.json` via `~/.config/biome`, `~/.config/typescript` or a sibling checkout. Treat all three as shared configs.
- Existing non-symlink destinations are backed up into `~/.dotfiles-backups/<run-id>/` with a manifest before linking; unchanged generated files and agent settings are never rewritten or backed up.
- GUI and macOS config (Ghostty, Rex, Karabiner, 1Password, Zed, `~/.macos`) is linked alongside shell and CLI config. Karabiner is linked as the whole `~/.config/karabiner` directory as Karabiner-Elements requires.
- Setup renders shell-specific env files at `~/.config/dot/env.zsh` and `~/.config/dot/env.fish` from `setup.env` so Zsh and Fish share one source of truth. Keep Fish compact (`config.fish` + `functions.fish`, not `conf.d` splits), and keep bootstrap scripts in Bash.
- Skill and plugin sources may hold standalone skills or complete plugins (plugin manifests take precedence over `SKILL.md`). Default `DOT_PLUGIN_MODE=link` symlinks each plugin root directly into host skill directories; `DOT_PLUGIN_MODE=package` installs versioned catalogs under `~/.local/share/dot/plugins/` via host CLIs. Do not mix both modes for the same source.
- Host agent settings are generated local files merged from templates by [`scripts/merge_agent_config.py`](scripts/merge_agent_config.py), never raw symlinks into tracked files. Shared preferences apply while runtime plugin state, marketplace registrations, trusted projects, and unknown local fields are preserved; model defaults seed new machines only; existing `mcp_servers` entries remain app-owned. Merges never delete live keys unless listed in `RETIRED` in the merge script.
- Keep volatile host state out of tracked config: auth state, remote-control IDs, trusted project lists, marketplace caches, browser client hashes, app build numbers, app-internal paths (`node_repl`), private vault paths, and machine-specific notification paths.
- Cursor CLI settings share a file with private runtime state. Only merge the two attribution flags from [agents/cursor.json](agents/cursor.json). Report changed settings by name only.

## 5. Runtime and State

- Keep machine-local secrets in `~/.zshrc.local` and `~/.config/fish/local.fish` (seeded once from the `.example` templates when absent) and keep `setup.env` ignored.
- Cross-machine updates never overwrite `setup.env`, `homebrew/Brewfile.local`, or shell local files.
- Homebrew layers are additive (`DOT_BREWFILES`): `homebrew/Brewfile.primary` is the shared baseline, `homebrew/Brewfile.personal` adds personal apps, and work machines omit personal and place extras in ignored `homebrew/Brewfile.local` without duplicating primary.
- `DOT_ONEPASSWORD_CHANNEL` (`stable`, `beta`, `nightly`) selects the matching 1Password cask per machine so prerelease app data is never downgraded.
- Precedence (highest to lowest): CLI flags (`--dry-run`, `--no-brew`, `--env-file`), `setup.env`, inherited process env for unset keys, then setup defaults. Optional feature toggles use literal `1` or `0`.
- The managed local CLI wrappers are `cho`, `fin`, and `tao`. Each uses `$TOOLS_HOME/<name>/<name>` by default. Keep both shell defaults, generated profiles, Codex settings and doctor checks aligned.
- Key overrides: `TOOLS_HOME`, `SKILLS_BASE`, `DOT_SKILL_SOURCES`, `DOT_BREWFILES`, `DOT_DEFAULT_SHELL` (`fish`, `zsh`, `none`, or an absolute path), and optional navigation paths `DOT_CLOUDSTORAGE_HOME`, `DOT_DROPBOX_HOME`, `DOT_VAULT_HOME`, `DOT_GDRIVE_HOME` (feed `oo`, `vault`, `dropbox`, `gdrive`).
- Agent browser defaults live at `~/.agent-browser/config.json` and `~/.agent-browser/chrome.json`; the managed Dia LaunchAgent lives at `~/Library/LaunchAgents/com.u29dc.dia-cdp.plist` on loopback port `9222`.
- High-impact write targets: `~/.zshrc`, `~/.zprofile`, `~/.config/fish/*`, `~/.config/dot/env.*`, `~/.gitconfig`, `~/.ssh/config`, `~/.config/*`, `~/.agent-browser/*`, host agent config directories, `~/Library/LaunchAgents/*`, and `~/Library/Application Support/com.mitchellh.ghostty/config`.

## 6. Validation

- Required repository gate: `bun run util:check`
- After shell or setup changes: run `bun run util:lint:shell`, `bun run util:lint:zsh`, `bun run util:lint:fish`, and dry-run `/bin/bash scripts/setup.sh --dry-run --no-brew` before real setup
- After env, template, or privacy changes: run `bun run doctor` to verify drift and privacy scans
- After Dia LaunchAgent or agent-browser changes: verify `http://127.0.0.1:9222/json/version` and one `agent-browser` command against the managed Dia session
- Verify changed symlink targets resolve cleanly and adopted real files are backed up under `~/.dotfiles-backups/<run-id>/`

## 7. Further Reading

- [`SETUP.md`](SETUP.md) - fresh-machine bootstrap, SSH/signing setup, and cross-machine updates
- [`agents/AGENTS.md`](agents/AGENTS.md) - global operating contract linked to AI agents
- [`homebrew/`](homebrew/) - shared and personal package inventories
- [`shell/`](shell/), [`terminal/`](terminal/), [`editor/`](editor/) - day-to-day config surfaces
