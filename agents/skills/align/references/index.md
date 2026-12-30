# Align Reference Assets

Canonical source for project bootstrap templates used by `/align`.

## Usage Rules

- Treat this folder as the template source of truth.
- Keep the global agent policy (`agents/AGENTS.md` in the dotfiles repo) policy-only; do not paste full file templates there.
- Preserve project-specific values when aligning existing repos.
- Use variants only when project type requires them.

## Templates

- `templates/AGENTS.md`: canonical repo-level agent instructions template.
- `templates/.gitignore`: baseline ignore patterns.
- `templates/package.json`: script naming, field order, and baseline tooling deps.
- `templates/tsconfig.json`: strict TypeScript defaults and path alias baseline.
- `templates/bunfig.toml`: native Bun `[install]`, `[run]`, `[test]`, `[fmt]`, and `[lint]` baseline.

- `templates/rust/workspace-lints.toml` provides opt-in workspace policies. Merge the sections and enable `[lints]` with `workspace = true` in each member. Pair with `templates/rust/clippy.toml` and verify with `cargo clippy --workspace --all-targets -- -D warnings`.

## Variants

- `variants/monorepo.package.fragment.json`: workspace and package export pattern.
- `variants/svelte-config.js.template`: SvelteKit baseline config.
- `variants/svelte-store.ts.template`: Svelte 5 runes store pattern.

## Sync Policy

- Update references when standards change.
- Prefer local references; fallback remote path: `https://github.com/u29dc/dot/tree/main/agents/skills/align/references`.
- Keep examples minimal, executable, and opinionated.
