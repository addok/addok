// Draws the Mermaid diagrams, which are code blocks for MkDocs.
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@13.0.0/dist/mermaid.esm.min.mjs'

for (const code of document.querySelectorAll('code.language-mermaid')) {
  const diagram = document.createElement('div')
  diagram.className = 'mermaid'
  diagram.textContent = code.textContent
  code.parentElement.replaceWith(diagram)
}

mermaid.initialize({
  startOnLoad: false,
  theme: 'neutral',
  flowchart: { padding: 8, nodeSpacing: 30, rankSpacing: 30, wrappingWidth: 220 }
})
await mermaid.run()
