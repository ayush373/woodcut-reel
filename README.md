# woodcut-reel

A Claude Code skill that remakes an existing reel/short as a carved **Woodcut Print** film: same audio, every frame
of the source re-carved in black ink on cream paper with one colour plate, a 4:5 plate inside the 9:16 safe zone,
Hinglish hook and captions with coloured key words, a carved title that prints and peels, and a clean
one-subject-per-plate montage.

- `skill/woodcut-reel/` is the source of truth: `SKILL.md`, `template/`, `scripts/`, `examples/`.
- `install.ps1` copies it to `~/.claude/skills/woodcut-reel` (re-run after edits) and installs the Python packages.

Built on the woodcut engine of the [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar) library (code: MIT).
The engine is copied from a local clone into each project by `new_project.py`; this repo contains no library code
or docs, and no source footage. Fonts: IM Fell English by Igino Marini (SIL OFL 1.1, `template/fonts/OFL.txt`).

Only remake footage you have permission to use.

## License

MIT, see [LICENSE](LICENSE). The bundled fonts stay under the SIL OFL 1.1.
