---
name: create-skill
description: Create or restructure an agent skill (SKILL.md plus optional scripts/, references/, assets/) in this dotfiles setup, shared by Claude Code and Pi. Use when the user wants to make a new skill, turn a workflow or prompt into a skill, split a large SKILL.md, or asks how skills are structured.
---

# Create a skill

Read `references/principles.md` first if you have not done so in this session.

## 1. Define it

Settle these with the user before writing. Ask only what you cannot infer.

- **Job:** the one task the skill performs. Split it if it does two unrelated things.
- **Triggers:** phrases and situations that should load it. Also, when it must *not* load.
- **Invocation:** automatic, or manual only (`disable-model-invocation: true`, Claude Code only).
- **Scope:** shared (Claude + Pi) or Claude-only. Default to shared.
- **Bundled files:** any deterministic step that should be a script, long docs for `references/`, templates for `assets/`.

## 2. Place it

| Scope | Location | Wiring |
|---|---|---|
| Shared (default) | `stow_files/.agents/skills/<name>/` | Symlink: `ln -s ../../.agents/skills/<name> stow_files/.claude/skills/<name>`. Pi reads `~/.agents/skills/` directly. |
| Claude-only | `stow_files/.claude/skills/<name>/` | None |

Never write into `stow_files/.claude/skills/synced/`. It is managed by Claude.

## 3. Write it

```
<name>/
├── SKILL.md          required: frontmatter + short workflow
├── scripts/          optional: executable code the agent runs
├── references/       optional: docs the agent reads only when needed
└── assets/           optional: templates, icons, fonts used in output
```

- Frontmatter: `name` (kebab-case, same as the directory) and `description`. See `references/principles.md` for how to write the description.
- Body: numbered steps, in imperative mood. Aim for under ~100 lines. Move detail into `references/` and say *when* to read each file.
- Refer to bundled files by path relative to the skill directory. For commands, use the full installed path (`~/.agents/skills/<name>/scripts/...`) so it works from any working directory.
- Scripts: include `-h/--help`, fail with a clear message, and print a short result line. Follow the repo's bash or Python style. Make them executable.
- Do not assume this skill is the only one loaded. Do not restate global rules from AGENTS.md.

## 4. Install and verify

```bash
stow -R -t ~ stow_files
./scripts/stow-verify
ls ~/.agents/skills/<name>/ ~/.claude/skills/<name>/   # shared skills
```

- Run each bundled script once (including `--help`) from a different directory.
- Test triggering: describe a matching task in a fresh session and confirm the skill loads. Also try a near-miss task that should not trigger it.
- Report results. Do not commit unless asked.
- When committing, the Claude symlink is gitignored by the `.claude/` rule. Stage it with `git add -f stow_files/.claude/skills/<name>`.

For formal evals or description tuning in Claude Code, the built-in `skill-creator` skill can help.
