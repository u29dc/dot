---
name: ship
description: Commit scoped work and handle explicit push, pull request and merge requests.
argument-hint: "[scope] [push] [pr] [merge]"
allowed-tools: Bash, Read, Write, Glob, Grep, Edit
---

# Ship

Use the requested scope and destination. A bare `/ship` requests a local commit. `push` authorises sending the requested commits upstream. `pr` requests publishing the specified branch and opening a pull request. Merge only on explicit request. Preserve narrower instructions and existing authorisation throughout.

1. Inspect branch, upstream, staged, unstaged and untracked changes. Read repository release rules, hooks and commitlint settings. Identify what belongs to this request. Check what a push would send, including earlier unpublished commits.
2. Verify the intended change using the repository gates. Inspect any automatic fixes. Group independent changes into reviewable commits unless the user chose a different grouping.
3. Preserve unrelated changes and the index. Never reset staging to form a batch. For selected whole tracked files use `git commit --only -m "<subject>" -- <paths>`. Stage only requested new paths. For partial files, preserve both versions and confirm the intended hunks before committing. If committing the staged selection, use the existing index as supplied.
4. Follow local message and signing rules. Otherwise use a concise imperative conventional subject and explain non-obvious rationale. Verify each commit with `git show` and compare the remaining status and staged diff to the starting state.
5. For an authorised push, verify the remote, target branch and outgoing range. Avoid force pushes. Check whether the target triggers deployment. For a pull request verify the base and head, describe the change and evidence, then check the resulting URL and status. Before an authorised merge verify the reviewed head, required checks, reviews and merge strategy.
6. Return commit IDs, destinations and links for actions taken. Distinguish local verification, remote acceptance and deployment.
