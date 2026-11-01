---
name: explain
description: Explain a concept, codebase, design, or result as a diagram or a self-contained HTML page saved to the shared artifacts directory. Use when the user asks to "explain", "visualize", "diagram", "draw", "make a page/HTML for", or wants help understanding something non-trivial. Also use to look up or reuse past artifacts.
---

# Explain

## 1. Check for prior work

Grep `~/Dropbox/notes/artifacts/INDEX.md` for the topic. If a match exists, read it and offer to reuse or revise it.

## 2. Pick a format

Pick the lightest format that makes the idea clear. If the user names a format, use it.

| Format | Use when | Output | Read |
|---|---|---|---|
| Text | Linear reasoning, short answer | Reply in chat, STE style | nothing more |
| Diagram | Structure, flow, state, sequence, dependencies | Mermaid in a `.md` file | `references/diagrams.md` |
| HTML | Many parts, comparisons, interactivity, step-through | One self-contained `.html` file | `references/html.md`, start from `assets/template.html` |

Paths are relative to this skill's directory (`~/.agents/skills/explain/`).

## 3. Save and index

- Save to `~/Dropbox/notes/artifacts/YYYY-MM-DD-<short-slug>.<ext>`. Create the directory if needed.
- Give every artifact a title and one-line summary. The format references say where.
- Do not overwrite an existing artifact. Use a `-v2` suffix, or edit in place only if the user asks.
- Run `python3 ~/.agents/skills/explain/scripts/artifacts-index.py`. It regenerates `INDEX.html` and `INDEX.md`. Do not edit either index by hand.
- Tell the user the full path. Run `xdg-open <path>` only if the user asks.

The local file is the source of truth. If the host has its own publishing tool (for example Claude Code artifacts), publish there only if the user asks.
