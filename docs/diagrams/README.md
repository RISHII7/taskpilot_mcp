# Diagram sources

Every diagram in the documentation is a PNG in [`../images/`](../images/), drawn from a
[Mermaid](https://mermaid.js.org) source file in this folder. The file names match, so
`architecture-components.mmd` produces `../images/architecture-components.png`.

## Why images, not inline Mermaid

GitHub draws a ` ```mermaid ` block itself, but many other viewers do not, or draw it badly: editor
Markdown previews, documentation sites and package pages either show raw text or fail with errors
such as `Cannot read properties of null (reading 'getAttribute')`, depending on the Mermaid version
they bundle and how they host it. A PNG looks the same everywhere, so the images are committed and
the sources are kept here for editing.

## Changing a diagram

1. Edit the `.mmd` file. Keep it conservative: no `<br/>` tags (use a shorter label), no `click`
   directives, and quote any label that contains punctuation.
2. Redraw it. This needs [Node.js](https://nodejs.org); the first run downloads a headless browser:

   ```bash
   npx -y @mermaid-js/mermaid-cli -i docs/diagrams/NAME.mmd -o docs/images/NAME.png -s 2 -b white
   ```

3. Open the PNG and check it by eye: no clipped labels, nothing overlapping.
4. Commit the `.mmd` and the `.png` together.

To redraw all of them:

```bash
for f in docs/diagrams/*.mmd; do
  n=$(basename "$f" .mmd)
  npx -y @mermaid-js/mermaid-cli -i "$f" -o "docs/images/$n.png" -s 2 -b white -q
done
```

## Adding a diagram

Write the `.mmd` file here, render it as above, and reference it from the document with a
descriptive alternative text, which is what screen readers and text-only viewers show:

```markdown
![Sequence diagram: how a tool call reaches the database](images/NAME.png)
```

(From the repository `README.md`, the path is `docs/images/NAME.png`.)

Name files `<document>-<what-it-shows>`, in lower case with hyphens.
