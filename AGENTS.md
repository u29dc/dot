# Dot

macOS workstation setup. Edit the source here. Setup links shared files into `$HOME` and renders host-specific settings from ignored `setup.env`. [SETUP.md](SETUP.md) covers installation, migration and recovery.

## Choose the owner

- [scripts/setup.sh](scripts/setup.sh) orchestrates single-purpose libraries under `scripts/lib/`. Keep bootstrap scripts compatible with macOS Bash 3.2. [scripts/lib/targets.sh](scripts/lib/targets.sh) is the shared inventory for setup and doctor. Put new managed destinations there. Executables in `terminal/bin/` link automatically except names starting with `_` or `.`.
- Keep shell configuration in `shell/`. Zsh and Fish consume generated profiles from the same env values. Keep Fish in its config and functions files. For `cho`, `fin` and `tao`, align both shells, generated profiles, Codex and doctor with `$TOOLS_HOME/<name>/<name>`.
- Other checkouts extend the root `biome.json` and `tsconfig.json` via managed links or sibling paths. Treat these and `bunfig.toml` as shared dependencies. Use native Bun formatting and linting. Keep the shared Biome file compatible with older consumers.
- Keep the shared, personal and Isembard Homebrew layers additive. Leave company-managed apps to IT. Local additions belong in ignored `homebrew/Brewfile.local`. Respect `DOT_ONEPASSWORD_CHANNEL` to avoid downgrading prerelease data. Karabiner needs the whole configuration directory linked.
- The [global agent contract](agents/AGENTS.md) is public and portable. Keep repository details here. [Agent settings](agents/) are templates. Change the [merge](scripts/merge_agent_config.py) and its [tests](tests/test_merge.py) together when changing ownership of a setting.

## Protect local state

- CLI flags take priority over `setup.env`, then inherited environment and defaults. Use literal `1` or `0` for toggles. [setup.env.example](setup.env.example) documents inputs. Preserve existing local env files, shell secrets, credentials and local Brewfiles. Keep identity, signing, SSH, 1Password and Dia configuration templated.
- Back up adopted files with the manifest under `~/.dotfiles-backups/<run-id>/`. Skip identical writes and backups. Replace changed settings atomically after checking the destination has not changed during the merge.
- Merge host settings into local files. Preserve local permissions, models, plugins, marketplaces, project trust, existing MCP server definitions and unknown fields. Retire only obsolete managed values. Cursor shares a file with credentials. Manage only the two attribution booleans. Report changed keys without values.
- A plugin manifest takes precedence over a standalone skill. Choose either `DOT_PLUGIN_MODE=link` or `package` for a source. Use `/bin/bash scripts/plugins.sh --dry-run` to preview reconciliation. For one host use `scripts/claude.sh` or `scripts/codex.sh` with `--dry-run` or a disposable `--dest` first.

## Verify

- `bun run util:test` runs isolated tests. The repository gate `bun run util:check` is read-only. Use `bun run util:format` and `bun run util:format:shell` for deliberate formatting. Enable native Git hooks with `bun run hooks` after reviewing them. Inspect the diff before and after.
- For setup or shell work run `/bin/bash scripts/setup.sh --dry-run --no-brew` before applying. Check changed links and the backup manifest. Run `bun run doctor` after template, env or privacy changes.
- For Dia or browser changes check the managed loopback endpoint at `http://127.0.0.1:9222/json/version` and one `agent-browser` command. The `agent-browser-dia-on`, `-off` and `-status` wrappers manage the LaunchAgent.
