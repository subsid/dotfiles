# HTML page guidelines

Start from `assets/template.html`. Copy it, then fill in the placeholders. It already has theme tokens (light and dark), base typography, cards, tables, `<details>`, buttons, and a two-column `.row` that stacks on narrow screens.

## Rules

- One file. Inline all CSS and JS. External scripts only from a pinned CDN version (for example `mermaid@11.4.1` on jsdelivr) and only if needed. The page must still be readable if the CDN fails.
- Set `<title>` (2-4 words) and `<meta name="description">` (one-line summary). The indexer reads both.
- Use the CSS variables from the template for every color. Do not hard-code colors, so dark mode works.
- Readable at 360px width. No horizontal page scroll; wrap wide tables in `.table-wrap`.
- No tracking, no external fonts, no secrets or credentials.

## Structure

1. Title and one-line lede.
2. Summary box: 3-5 bullets that stand on their own.
3. Numbered sections, from big picture to detail.
4. `<details>` for depth that most readers can skip.
5. Footer with sources (papers, `path:line`, URLs).

Write prose in STE style: short sentences, active voice, one term per concept.

## Diagrams in the page

- Prefer inline SVG with `viewBox` and `width:100%`. Style text and shapes with CSS classes that use the theme variables (`fill: var(--fg)`).
- Define arrowheads once in `<defs>` as a `<marker>`; color the marker path with a theme variable.
- Use Mermaid via CDN only for large graphs that are tedious to lay out by hand.

## Interactivity

Add it only when it helps understanding. Patterns that work:

| Pattern | Use for |
|---|---|
| Step-through (Prev/Next + clickable diagram blocks) | Pipelines, forward passes, algorithms |
| Toggle / segmented control | Comparing configurations or sizes; recompute numbers live |
| Resample button | Randomized processes (masking, sampling, dropout) |
| Slider | One continuous parameter and its effect |
| Hover highlight | Linking a diagram part to its text or equation |

Compute derived numbers (shapes, parameter counts) in JS from the inputs, not by hand, and check them against a known reference.

## Before finishing

- Syntax-check inline JS: extract the `<script>` body and run `node --check` on it.
- Verify any numbers you state against a source.
