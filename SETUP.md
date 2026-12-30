# SETUP

Fresh macOS setup and cross-machine update runbook for this dotfiles repository. Use it directly or ask an agent to follow it.

Setup is staged because a fresh Mac does not yet have Homebrew, 1Password SSH keys, Git signing, cloud paths, or optional skill folders.

## 1. Order

```text
macOS
 -> Apple command line tools
 -> Homebrew
 -> 1Password and ChatGPT
 -> clone this repo over HTTPS
 -> create setup.env
 -> first setup pass
 -> create or import SSH keys
 -> register GitHub keys
 -> final setup pass
 -> verification
```

`setup.env` holds machine-local settings. Create it from `setup.env.example` on a new machine and keep it private. Keep the existing file when updating.

Choose one line for `setup.env`. Homebrew installs each selected layer in order.

```sh
DOT_BREWFILES="homebrew/Brewfile.primary:homebrew/Brewfile.personal"
DOT_BREWFILES="homebrew/Brewfile.primary:homebrew/Brewfile.isembard"
```

Put shared packages in [Brewfile.primary](homebrew/Brewfile.primary), personal additions in [Brewfile.personal](homebrew/Brewfile.personal) and work additions in [Brewfile.isembard](homebrew/Brewfile.isembard). Keep company-managed software outside these files. Append the ignored `homebrew/Brewfile.local` only for machine-specific extras.

Use `./scripts/setup.sh --brew-only` to apply the selected packages and refresh the shell profile without changing other dotfiles. Only the personal profile uses the App Store. Sign in with the account that owns the apps. Setup uses T3 Code Nightly and keeps the installed Ghostty channel. Removing an entry stops future installs. Uninstall an unwanted app separately after checking its data and shared helpers.

Set `DOT_ONEPASSWORD_CHANNEL` (`stable`, `beta`, or `nightly`) in `setup.env` to match that Mac's existing 1Password channel. Installing stable over newer prerelease data can prevent 1Password from opening. Setup stops on a Homebrew channel conflict.

## 2. Bootstrap

```sh
xcode-select --install

/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
eval "$(/opt/homebrew/bin/brew shellenv)"

# On an existing Mac, keep the installed app. For restored beta or nightly
# data, choose 1password@beta or 1password@nightly before installing.
brew install --cask 1password-cli codex chatgpt
test -d /Applications/1Password.app || brew install --cask 1password

mkdir -p "$HOME/_git"
git clone https://github.com/u29dc/dot.git "$HOME/_git/dot"
cd "$HOME/_git/dot"
cp setup.env.example setup.env
chmod 600 setup.env
```

`$HOME/_git/dot` is a convention, not a requirement; `scripts/setup.sh` resolves the repo root relative to itself from any working directory.

Open and sign in to 1Password and ChatGPT before continuing.

## 3. Agent Prompt

If using an agent on the new machine:

```text
Open the cloned dotfiles repository.
Read AGENTS.md and SETUP.md.
Interview me for setup.env values.
Run a dry run before applying setup.
Do not enable Git or 1Password rendering until the 1Password SSH items exist and the GitHub public keys are registered.
```

Required answers: machine label, shell, Brewfiles, Git name/email, 1Password vault, SSH auth item, SSH signing item, public signing key, local cloud paths, extra skill paths, and feature toggles.

## 4. First Setup

Use this first-pass shape before SSH items are ready:

```sh
DOT_BREWFILES="homebrew/Brewfile.primary:homebrew/Brewfile.personal"
DOT_DEFAULT_SHELL=fish

DOT_ENABLE_DIA=1
DOT_ENABLE_ONEPASSWORD=0
DOT_ENABLE_SYSTEM_EXTENSIONS=1
DOT_ENABLE_CODEX_CONFIG=1
DOT_ENABLE_GIT_CONFIG=0

DOT_DROPBOX_HOME=""
DOT_VAULT_HOME=""
DOT_GDRIVE_HOME=""
DOT_SKILL_SOURCES=""
```

Preview, then apply:

```sh
./scripts/setup.sh --dry-run --no-brew
./scripts/setup.sh
```

Restart the terminal after setup. Fish becomes the login shell when `DOT_DEFAULT_SHELL=fish`; Zsh remains available with `zsh`.

## 5. SSH and Signing

Use one SSH authentication key and one SSH signing key per machine. Suggested 1Password item names:

```text
GitHub SSH Auth YYYY-MM MACHINE
GitHub SSH Sign YYYY-MM MACHINE
```

In 1Password, enable the SSH agent and create both SSH key items. In GitHub, register the auth public key as an Authentication Key and the signing public key as a Signing Key.

## 6. Final Env

After the 1Password items exist and GitHub has the public keys:

```sh
DOT_ENABLE_ONEPASSWORD=1
DOT_ENABLE_GIT_CONFIG=1

DOT_GIT_USER_NAME="Your Name"
DOT_GIT_USER_EMAIL="your verified GitHub email"
DOT_GIT_SIGNING_KEY="ssh-ed25519 AAAA... signing-public-key ..."
DOT_GIT_ALLOWED_SIGNER_PRINCIPALS="old@example.com,your verified GitHub email"
DOT_GIT_EXTRA_ALLOWED_SIGNERS=""
DOT_GIT_ALLOWED_SIGNERS_FILE="$HOME/.config/git/allowed-signers"

DOT_OP_VAULT="Private"
DOT_OP_SSH_AUTH_ITEM="GitHub SSH Auth YYYY-MM MACHINE"
DOT_OP_SSH_SIGN_ITEM="GitHub SSH Sign YYYY-MM MACHINE"
```

`DOT_GIT_SIGNING_KEY` is the public signing key line, not the item name, fingerprint, or private key. `DOT_GIT_ALLOWED_SIGNER_PRINCIPALS` accepts comma-separated commit emails for the current key (defaults to `DOT_GIT_USER_EMAIL`); `DOT_GIT_EXTRA_ALLOWED_SIGNERS` optionally retains previous public signing keys during key rotation.

Optional local paths (leave blank when unavailable):

```sh
DOT_CLOUDSTORAGE_HOME="$HOME/Library/CloudStorage"
DOT_DROPBOX_HOME="$DOT_CLOUDSTORAGE_HOME/Dropbox"
DOT_VAULT_HOME="$DOT_DROPBOX_HOME/<vault-folder>"
DOT_GDRIVE_HOME=""
DOT_SKILL_SOURCES="$HOME/path/to/skills:$HOME/other/skill"
```

Separate multiple `DOT_SKILL_SOURCES` with `:`. Default `DOT_PLUGIN_MODE=link` symlinks plugin roots and standalone skills directly into host skill directories; set `DOT_PLUGIN_MODE=package` (after removing live root links) for versioned CLI installs under `~/.local/share/dot/plugins/`. See [`AGENTS.md`](AGENTS.md) for settings-merge and plugin-reconciliation invariants.

For agent-only maintenance without Homebrew, shell, or system setup (Python helpers run via `uv run --no-project --python ">=3.11"`):

```sh
/bin/bash scripts/plugins.sh --dry-run
/bin/bash scripts/plugins.sh
```

Keep extra Git credential sections in `~/.config/dot/gitconfig.local` and extra SSH agent entries in `~/.config/dot/1password-agent.local.toml`. Both files are optional. Use mode `600` and complete sections. Setup appends each file verbatim to its matching template. Review the generated settings with doctor before applying changes.

## 7. Final Setup

```sh
./scripts/setup.sh --dry-run --no-brew
./scripts/setup.sh
./scripts/doctor.sh
```

Switch this repo remote to SSH after GitHub SSH works:

```sh
ssh -T git@github.com
git remote set-url origin git@github.com:u29dc/dot.git
```

Apply macOS preferences once (`--audit` previews changes without sudo):

```sh
~/.macos --audit
~/.macos
```

## 8. Verify

```sh
printf 'login shell: %s\n' "$SHELL"
fish --version
zsh --version

ssh-add -l
ssh -T git@github.com

git config --global --get user.name
git config --global --get user.email
git config --global --get user.signingkey

test -f ~/.codex/config.toml && echo "codex config exists"

agent-browser-dia-status
agent-browser-dia-on
agent-browser-dia get cdp-url
```

Optional signing smoke test:

```sh
git commit --allow-empty -m "test: verify signing"
git log --show-signature -1
git reset --soft HEAD~1
git reset
```

`agent-browser-dia open URL` navigates the controlled tab; `agent-browser-dia tab new about:blank` opens a new tab.

## 9. Updating Another Mac

Each Mac keeps its own ignored `setup.env`, `homebrew/Brewfile.local`, and shell local files (`~/.zshrc.local`, `~/.config/fish/local.fish`). Setup reads `setup.env` and never rewrites it. On a fresh clone, restore only that Mac's own settings. Review any staged or untracked work before pulling.

```sh
git status --short
git pull --ff-only
./scripts/setup.sh --dry-run --no-brew
./scripts/setup.sh
./scripts/doctor.sh
```

Use `./scripts/setup.sh --no-brew` for config-only updates, then restart the shell to load regenerated environment files. On a work Mac without Git signing or 1Password SSH keys yet, keep `DOT_ENABLE_GIT_CONFIG=0` and `DOT_ENABLE_ONEPASSWORD=0`.

For a fresh dot checkout, review `.githooks/` and run `bun run hooks` once. This sets the local hooks path only. The pre-commit hook validates a temporary copy of the index. Partial commits leave unstaged edits alone. The commit message hook checks the subject. Use `bun run util:format` and `bun run util:format:shell` for deliberate fixes.

For repository development, run `bun install --frozen-lockfile` after pulling dependency changes, followed by `bun run util:check`. Use Bun 1.5 or later. The checks use native Bun formatting and linting, then load the shared Biome config with the pinned Biome CLI. Other projects extend that file across Biome 2.4 and 2.6. Keep recommended defaults implicit and version-specific nursery rules local to each project.

Claude uses the local, locked ccstatusline executable. A full `upd` checks for newer tool releases. Run `bun update --latest` in this checkout to refresh it with the other tools. Review and commit the lockfile, then use `bun install --frozen-lockfile` on the other Mac. Rendering a prompt does not install software. Custom status commands stay local.

The optional Oxc presets live at `.oxlintrc.json` and `.oxfmtrc.json`. Use `bun run util:oxlint` or `bun run util:oxfmt` to check them explicitly. For a project using Oxc, copy the presets and install its own tooling. Keep machine paths out of project files.

The linked `~/.bunfig.toml` provides package manager defaults. Inside a project, use its own `bun fmt` and `bun lint`. In a directory without a Bun config, use `bfmt` or `blint` from Zsh or Fish to select the personal rules explicitly. Both skip project scripts. The Markdown editor command uses Bun and the local table compactor without downloading tools.

The first full setup with an older linked Vercel formula fetches the replacement cask, unlinks the formula and installs the cask. A failed install attempts to relink the old formula. Setup leaves the old formula installed for recovery.

## 10. Recovery

If validation fails, fix the named variable in `setup.env`. Check old local layers for duplicate or conflicting app channels. Preview the configuration again, then run setup with Homebrew enabled to complete any pending installs.

```sh
./scripts/setup.sh --dry-run --no-brew
./scripts/setup.sh
```

If GitHub SSH needs interactive authorization, `DOT_DOCTOR_SKIP_SSH=1 ./scripts/doctor.sh` skips just that probe. Check authentication separately in a terminal.

```sh
ssh-add -l
cat ~/.ssh/config
cat ~/.config/1Password/ssh/agent.toml
ssh -T git@github.com
```

Git signing checks:

```sh
git config --global --get gpg.format
git config --global --get gpg.ssh.program
git config --global --get gpg.ssh.allowedSignersFile
git config --global --get user.signingkey
cat ~/.config/git/allowed-signers
```

## 11. Safety

- Clone over HTTPS first; switch to SSH only after keys work.
- Never commit `setup.env`, private keys, tokens, auth state, local agent state, machine IDs, personal paths, or vault contents.
- An optional `ELEVENLABS_API_KEY` in private `setup.env` is written to both owner-only shell env files. Leave it blank to keep credentials in the shell local files.
- Do not casually overwrite human browser profiles or reset the normal Dia profile.
- Always run `--dry-run` before applying setup on a new machine.

## 12. Rust projects

Start from the optional [workspace lints](templates/rust/workspace-lints.toml) and [Clippy settings](templates/rust/clippy.toml). Enable workspace lints in each member. Check with `cargo clippy --workspace --all-targets -- -D warnings`. Keep compiler targets, release profiles, credentials and linkers with their owner. Setup leaves the global Cargo configuration alone.

## 13. Routine package updates

| Command       | Scope                                                                                                               |
| ------------- | ------------------------------------------------------------------------------------------------------------------- |
| `upd --check` | Inspect formulae, eligible casks and manual installers without requesting a metadata refresh or upgrading packages. |
| `upd --quick` | Refresh Homebrew, upgrade packages and verify changes. Skip the separate housekeeping and Codex steps.              |
| `upd`         | Run the full update including autoremove, cache cleanup and Codex postflight.                                       |

The updater uses jq from the primary Brewfile. Manual installers stay untouched. Invalid or ambiguous inventory stops the run. Administrator authentication waits until cask upgrades are due. An upgrade failure or incomplete verification skips cleanup so you can investigate before retrying.

### Update diagnostics

- Both inventory and upgrade use `--greedy-latest`. Homebrew checks versionless downloads and eligible app bundles. Self-updating installers without a comparable app bundle stay with the vendor updater. `brew outdated --greedy` can list stale receipts, so avoid enabling global greedy overrides.
- If a service leaves an unwritable `bin` or `sbin` directory in an inactive keg, `upd` reports the path and excludes that formula from cleanup for this run. Verify the old version with `brew cleanup --dry-run <formula>` and check the active link under `$(brew --prefix)/opt`. Restore ownership only on the confirmed old directory, then run `brew cleanup <formula>` as yourself. Never run Homebrew as root.
- Codex checks are read-only. Use `codex login status` to check authentication, `codex login` to sign in and `codex doctor --summary` for warnings. Invalid reports and failed diagnostics still fail the update. Manage remote control separately with `codex remote-control start` when desired.
