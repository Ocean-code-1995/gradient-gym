---
name: excalidraw-diagram
description: "Create or revise editable Excalidraw technical diagrams and inspect rendered PNG previews for Gradient Gym."
---

# Excalidraw Diagram

Adapted from coleam00/excalidraw-diagram-skill at 8646fcc9f74f38539c6cdb4c969723336a96ddcd via Elumena.

Identify the reader's question and verify actual boundaries against code or label the design proposed. Show a transformation with a concrete public or synthetic example: e.g. two solutions sharing a task ID move together into one partition. Never expose private traces to network-loaded scripts.

Read the [palette](references/color-palette.md), [element templates](references/element-templates.md) and [JSON structure](references/json-schema.md) when authoring. Choose a timeline for stages, parallel lanes for comparisons or branching for splits. Keep labels legible without color. Build large diagrams section by section with stable IDs; check both ends of connections.

Store matching .excalidraw and .png files beside the Markdown page under assets/<page-stem>/. Embed the preview with alt text and link the editable source. Move both when promoting a plan.

From the repository root, use Python 3.11+ and an isolated renderer. The HTML template loads Excalidraw 0.18.0 from esm.sh; network and Chromium are required. Install Chromium only if needed and authorized.

```sh
uv run --no-project --with playwright==1.64.1 playwright install chromium
uv run --no-project --with playwright==1.64.1 python .agents/skills/excalidraw-diagram/references/render_excalidraw.py <diagram.excalidraw>
```

View the PNG at reading size. Check clipped text, contrast, overlapping elements, arrow routing, bindings and example accuracy. Fix and re-render until readable. If blocked, report what remains unverified; JSON validation alone is not visual review.
