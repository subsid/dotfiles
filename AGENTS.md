# AGENTS.md - dotfiles repository guidance

## Overview

This repo manages personal Arch Linux dotfiles using GNU Stow.
Most edits happen under `stow_files/`, then symlink into `~`.

- Stow source of truth: `stow_files/`
- Shared agent config: `stow_files/.agents/`
- Global Claude config: `stow_files/.claude/`
- Global Pi config: `stow_files/.pi/agent/`

Agent config layout:
- Canonical shared instructions: `stow_files/.agents/AGENTS.md`
- Claude instructions: `stow_files/.claude/CLAUDE.md` -> `../.agents/AGENTS.md`
- Pi instructions: `stow_files/.pi/agent/AGENTS.md` -> `../../.agents/AGENTS.md`
- Shared skills: `stow_files/.agents/skills/`
- Claude skills: `stow_files/.claude/skills/*` symlink to shared skills
- Pi also reads skills from `~/.agents/skills/` directly

## Rules discovered in repo

- No `.cursorrules` found.
- No `.cursor/rules/` directory found.
- No `.github/copilot-instructions.md` found.

If any are added later, treat them as higher-priority constraints than this file.

## Build, lint, and test commands

## Core workflow (stow)

```bash
# Apply dotfiles into $HOME
stow -t ~ stow_files

# Recreate links after edits
stow -R -t ~ stow_files

# Remove links
stow -D -t ~ stow_files

# First-time setup on a machine with preexisting files
stow -t ~ stow_files --adopt
```

## Linting

```bash
# Shell lint (single file)
shellcheck scripts/keyboard_remap.sh

# Shell lint (all local scripts)
shellcheck scripts/*.sh

# Format shell scripts in place
shfmt -i 2 -w scripts/*.sh

# Fast syntax check for one script
bash -n stow_files/.config/tmux/tmux-sessionizer.sh
```

## Tests

There is no single global test runner for this repository.
Use file-specific/manual verification depending on what changed.

```bash
# Verify stow symlinks and stow-managed home links
./scripts/stow-verify

# tmux workspaces + sessionizer (stow_files/bin/tmux-*), isolated tmux server
bash scripts/test-tmux-workspaces.sh

# Old tmux sessionizer test suite (stow_files/.config/tmux/, used by `tsd`)
bash stow_files/.config/tmux/test_tmux-sessionizer.sh

# "Single test" equivalent in this repo: run one script check directly
bash -n stow_files/.config/tmux/tmux-sessionizer.sh
shellcheck stow_files/.config/tmux/tmux-sessionizer.sh

# Debug-run one script
bash -x scripts/keyboard_remap.sh
```

Notes:
- `scripts/rofi*` directories are git submodules/upstream projects.
- Do not rewrite upstream test systems unless explicitly requested.

## Manual verification checklist

After changing dotfiles, run:

1. `./scripts/stow-verify`
2. `stow -R -t ~ stow_files`
3. `./scripts/stow-verify` again when changing symlinks or stow-managed paths.
4. Reload shell (`source ~/.bash_profile`) or open a new terminal.
5. Verify the changed behavior in the target tool (bash, tmux, nvim, i3, Claude, Pi, etc.).
6. Check startup output for warnings/errors.
7. Check for failed user services: `systemctl --user --failed`

## Long-running user daemons

Start background programs from a systemd user unit, not from an i3 `exec`.
A bare `exec` line dies silently and nothing restarts it.

- Unit file: `stow_files/.config/systemd/user/<name>.service`
- Use `Restart=always`, `RestartSec=2` in `[Service]`, and
  `StartLimitIntervalSec=0` in `[Unit]` (systemd ignores it in `[Service]`).
- Use `%h` for the home directory, not a fixed path.
- Log to the journal. Do not redirect to `/tmp`: systemd-tmpfiles deletes
  those files after 10 days, so the crash log disappears.
- Do not log to a file from a program that block-buffers stdout. Run the
  program under a pty instead:
  `ExecStart=/usr/bin/script -q -f -e -c "<cmd>" /dev/null`
- Start the unit from i3 with:
  `exec --no-startup-id sh -c 'systemctl --user start <name>.service'`
- Verify with `systemctl --user status <name>` and
  `journalctl --user -u <name>`.

## Style guide

## General

- Keep changes minimal and scoped to the task.
- Prefer editing existing files over creating new ones.
- Keep machine-local secrets/settings out of tracked files.
- Do not commit credentials, tokens, or host-specific private paths.

## Bash style

- Shebang: `#!/usr/bin/env bash`
- Strict mode for scripts: `set -euo pipefail`
- Indentation: 2 spaces
- Function names: `snake_case`
- Global/env names: `UPPER_CASE`
- Local variables inside functions: `local var_name`
- Prefer `$(...)` over backticks
- Always quote variables: `"$var"`
- Use arrays for package lists and argument-safe iteration
- Add comments only for non-obvious behavior

Example patterns used in this repo:

```bash
cmd_exists() { command -v "$1" &>/dev/null; }
local packages=(git base-devel)
sudo pacman -S --needed "${packages[@]}"
```

## Lua (Neovim) style

- Match existing indentation in the file (2 or 4 spaces).
- Require/import modules at top-level locals when practical.
- Use descriptive names (`opts`, `map`, `plugin`, `tb`).
- Keep plugin config blocks grouped by feature.
- For keymaps, include `desc` when adding new mappings.

## Imports and dependencies

- Bash: use `source` only for known dotfiles or controlled script fragments.
- Lua: avoid adding new plugin dependencies unless requested.
- Prefer existing utilities/functions over introducing new abstractions.

## Types and data handling

- Bash has no static types: guard assumptions explicitly.
- Treat external command output as untrusted input; quote and sanitize.
- Avoid mixed/implicit formats when editing structured files (JSON/Lua).
- Keep JSON valid (double quotes, no trailing commas).

## Error handling

- Fail fast in scripts that automate setup (`set -euo pipefail`).
- Return non-zero on failures and print actionable error messages.
- Use small helper functions (`info`, `warn`, `err`) for consistent output.

## Naming conventions

- Scripts/files: lowercase with hyphen or underscore, consistent with directory.
- Bash functions: `verb_object` style when possible (`setup_php`, `cmd_exists`).
- Git commits: imperative mood, concise, optionally scoped (`[nvim]`, `[tmux]`).

## Git and change hygiene

- Check `git status` and `git diff` before committing.
- Keep unrelated changes in separate commits.
- Do not force-push or use `--no-verify` unless explicitly requested.
- Do not amend prior commits unless explicitly requested.

## Submodules and boundaries

Submodules configured in `.gitmodules` include rofi/rofi-emoji/rofi-pass/etc.

- Treat submodule code as upstream unless the task explicitly targets it.
- Prefer changes in `stow_files/` and first-party scripts.

## Key paths

- Repository guide (this file): `AGENTS.md`
- README: `README.md`
- Setup script: `my-arch-setup`
- Stow verifier: `scripts/stow-verify`
- Canonical shared agent config: `stow_files/.agents/AGENTS.md`
- Shared skills: `stow_files/.agents/skills/`
- Claude config: `stow_files/.claude/`
- Pi config: `stow_files/.pi/agent/`
