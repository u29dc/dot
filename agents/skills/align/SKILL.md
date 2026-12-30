---
name: align
description: Bootstrap or align projects to strict quality standards
argument-hint: [project-type or preferences]
allowed-tools: Bash, Read, Write, Glob, Grep, Edit
---

# Align

Audit and enforce project baseline standards using canonical templates under this skill's `references/` directory, including the canonical repo-level agent-doc template at `references/templates/AGENTS.md`. Paths below are relative to this skill's directory, not to the project being aligned.

## How to Use

- `/align` - full audit + fix pass for current project
- `/align <project-type>` - enforce variant-specific rules (`svelte`, `next`, `monorepo`, `go`, `cli`)
- `/align dry-run` - report only, no file mutations

## Arguments

Optional: `$ARGUMENTS`

- project type override: `svelte | next | monorepo | go | cli`
- scope limiter: `only scripts`
- dry run: `dry-run`

## Workflow

1. Detect project type and package/runtime context.
2. Load canonical references from `references/index.md` and `references/templates/AGENTS.md` when aligning root agent documentation.
3. Audit existing config files and root agent docs against policy and templates.
4. Report drift (missing files, invalid patterns, rule violations).
5. Apply minimal corrective edits while preserving valid project-specific intent.
6. Install missing tooling dependencies required by configured scripts.
7. Inspect existing hooks before proposing a repository-local native hook.
8. Run available quality checks.
9. Report changed files, unresolved gaps, and next actions.

## Canonical Sources

- Primary: `references/index.md`
- Agent docs template: `references/templates/AGENTS.md`
- Templates: `references/templates/`
- Variants: `references/variants/`
- Remote fallback: `https://github.com/u29dc/dot/tree/main/agents/skills/align/references`

## Standards Contract

### package.json

- MUST enforce field order: `name > version > type > private > workspaces > repository > scripts > devDependencies > dependencies`
- MUST enforce script namespace `util:*`.
- Keep hook installation explicit and local to the repository. Preserve custom hook paths.
- MUST set typecheck script:
    - default: `bun check`
    - svelte default: `svelte-kit sync && bun check && svelte-check --tsconfig ./tsconfig.json`
- SHOULD preserve existing compatible variants (`svelte-check-rs`, custom tsconfig).

### Core config files

- Use reviewed native Git hooks if requested. Check staged content without rewriting files or stashing changes.
- MUST align `bunfig.toml` with native Bun `[fmt]` (`bun fmt`) and `[lint]` (`bun lint`) baseline config.
- Verify native lint support with `bun --help` before using the template command. For older Bun versions, use the project's compatible linter or the optional .oxlintrc.json preset. Run the resulting lint script and check that it rejects a deliberate rule violation.
- MUST align `tsconfig.json` strict-mode baseline and alias contract.
- MUST align `.gitignore` baseline patterns.
- For Rust workspaces, review the optional lint and Clippy templates. Keep flags and targets local to projects.

### AGENTS.md

- MUST treat `references/templates/AGENTS.md` as the canonical root agent-doc template.
- MUST keep root agent docs repo-wide, concise, and operational.
- SHOULD mirror to `CLAUDE.md` only when needed for tool compatibility.
- SHOULD keep `README.md` human-facing unless the repository is intentionally agent-first.
- SHOULD move subtree-specific guidance into nested `AGENTS.md` files or linked docs near the code.

## Safety Rules

- MUST preserve valid project-specific configuration unless explicitly overridden.
- MUST avoid destructive resets and unrelated file rewrites.
- MUST report before/after intent in dry-run mode.
- SHOULD infer scope enums from repository structure and commit history.
- SHOULD prefer small, reviewable edits over full-file replacement when practical.

## Quality Standards

- No unresolved template placeholders.
- No broken config syntax after updates.
- All aligned files trace back to canonical references.
- Drift report includes exact file-level diffs or rule-level findings.
- Skill text remains policy-focused; template payloads stay in `references/`.
