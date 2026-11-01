# Diagram guidelines

- Prefer Mermaid in a fenced block inside a `.md` file. Types: `flowchart`, `sequenceDiagram`, `stateDiagram-v2`, `classDiagram`, `erDiagram`.
- File layout: `# Title`, then a one-paragraph summary (the indexer reads it), then the diagram, then 2-5 lines of notes.
- Use ASCII only for small diagrams shown inline in chat. Do not save those.
- Show the real mechanism: actual component, function, and data names from the source. No generic boxes.
- Label edges with what flows along them (data, call, event), not just arrows.
- Keep to about 15 nodes or fewer. Split into several diagrams if larger.
- If the diagram needs interactivity or rich annotation, make an HTML page instead (see `html.md`).
