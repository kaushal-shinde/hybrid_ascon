# Template and package provenance

- Template repository: https://github.com/pulkitverma25/IITG_Thesis_Template
- Snapshot commit: `d02620f2abbebb739f649e35018f4ff205a9f6ee` (master at migration).
- Retrieved: 11 November 2026.
- Template author: Pulkit Verma; the upstream README describes it as a personal
  template derived from the IITG-EEE thesis template by Gaurav Saxena and earlier
  thesis templates. Upstream `IITG_Thesis.tex` states CC BY-NC-SA 3.0.
- `Thesis.cls` is copied unchanged. Its original attribution remains in the file.
- Logo EPS assets and the original `Missing_Styles/` files come from that snapshot.
  A PDF copy of the color EPS logo is supplied for pdfLaTeX builds.
- Missing caption, subfig, booktabs and setspace dependencies were obtained from
  Ubuntu Noble's `texlive-latex-recommended` package, version 2023.20240207-1,
  extracted locally without modifying the system TeX installation. Package files
  retain their original headers/license notices.

The customized entry point omits unused example packages and example chapters,
adds the manuscript's pseudocode formatting, and uses the existing experiment
content as numbered chapters. The front matter is customized for the supplied
student details, with unfinished administrative pages clearly identified.
The source theorem environments, page layout and chapter-based counters come
from the upstream class.

Compatibility fixes: the manuscript's duplicated `eq:sipround` label in the
background chapter is renamed, IEEE-only drop-cap/title commands are removed,
starred two-column figures become single-column thesis figures, and the long
experimental paths are made breakable. Short figure/table captions are used
in the front-matter lists while full captions remain beside the items.
