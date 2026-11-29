# research/

Vendored **Bitsy v8.15** engine (from github.com/ledgamedev/bitsy), trimmed to
what this project actually uses:

- `bitsy/editor/script/generated/resources.js` — the single file the tools
  load at runtime (`tools/build_html.js`, `test/load_engine.js`,
  `test/build_smoke.js` read it and pull the engine + export template out of
  the embedded `Resources` map).
- `bitsy/editor/script/engine/*.js` — the same engine as readable source, for
  reference when reading engine behavior (exits, items, dialog, rendering).

Everything else from the upstream repo (editor UI, classic/, images, fonts,
node_modules) was deleted. The PuzzleScript sources that were here during
development (`ps/`, `ps2/`, various downloaded HTML) are gone too — they were
only consulted while writing the parser and are re-clonable from GitHub.
