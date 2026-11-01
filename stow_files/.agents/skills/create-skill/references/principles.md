# Skill design principles

## What a skill is

A folder with:

| Item | Required | Purpose |
|---|---|---|
| `SKILL.md` | yes | Markdown instructions with YAML frontmatter |
| `scripts/` | no | Executable code (Python, Bash, ...) |
| `references/` | no | Documentation loaded as needed |
| `assets/` | no | Templates, fonts, icons used in output |

## Progressive disclosure

Skills load in three levels. Each level costs context only when it is needed.

| Level | Content | When loaded |
|---|---|---|
| 1 | Frontmatter (`name`, `description`) | Always, in the system prompt, for every skill |
| 2 | `SKILL.md` body | When the agent decides the skill is relevant |
| 3 | Linked files in the skill directory | Only when the body points to them and the task needs them |

Consequences:

- The **description** does all the triggering work. Keep it short, but state both *what* the skill does and *when* to use it. Include the words a user would actually type ("diagram", "explain", "grill me").
- The **body** must be lean. Every line loads each time the skill triggers.
- Put branch-specific detail (one format, one provider, one edge case) in `references/`. The body says which file to read in which case.
- Put deterministic or repeated work in `scripts/`. A script runs without its source going into context, and it gives the same result every time.

## Composability

The agent can load several skills at once. A skill must work next to others:

- Do not claim to be the only capability or override other skills.
- Keep the scope narrow; hand off to other skills by name when relevant.

## Portability

Skills work the same across Claude.ai, Claude Code, the API, and other agents that read the format (for example Pi), as long as the environment has the dependencies. To stay portable:

- Use only standard frontmatter (`name`, `description`) for core behavior. Treat tool-specific fields (`disable-model-invocation`, `allowed-tools`) as optional extras that other agents ignore.
- Declare dependencies (CLI tools, Python packages) in the body, and prefer the standard library.

## Skills vs MCP

- MCP (connectors) gives the agent tools and data access: the kitchen.
- Skills give the agent workflows and know-how for using them: the recipes.
- A skill can sit on top of an MCP server to encode how to use its tools well.

## Description checklist

- [ ] Says what the skill does in one sentence.
- [ ] Says when to use it, with concrete trigger phrases.
- [ ] Says when *not* to use it, if a near-miss is likely.
- [ ] Under ~1024 characters.
