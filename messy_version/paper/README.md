# IITG thesis sources

This folder now follows the structure of
[pulkitverma25/IITG_Thesis_Template](https://github.com/pulkitverma25/IITG_Thesis_Template)
using its `Thesis.cls`, A4 two-sided layout, margins, spacing and front/main/back
matter conventions. This is an adaptation of that personal template, not a
claim of institutional format approval.

## Build

From the repository root:

```bash
bash paper/build.sh
```

Outputs are `paper/IITG_Thesis.pdf` and an identical compatibility copy,
`paper/main.pdf`. The thesis uses pdfLaTeX and BibTeX. Its logo has already been
converted to PDF, so subsequent builds do not need EPS conversion or shell escape.
`main.tex` is also a compatibility entry point for editors that previously built
that filename. If building it directly, use pdfLaTeX, BibTeX, then pdfLaTeX twice.

## Structure

```text
IITG_Thesis.tex                 Thesis entry point
Thesis.cls                     Upstream thesis class
Config/ThesisDetails.tex        Title, author, roll number, supervisor, degree/date
Config/Pseudocode.tex           Existing algorithm formatting, chapter-numbered
Warehouse/                     Cover, declaration, certificate, acknowledgements,
                               abstract, abbreviations, publications
Chapters/Chapter01/Chapter01.tex Introduction
Chapters/Chapter02/Chapter02.tex Related work
Chapters/Chapter03/Chapter03.tex Background and motivation
Chapters/Chapter04/Chapter04.tex SipCon64 architecture
Chapters/Chapter05/Chapter05.tex Security analysis
Chapters/Chapter06/Chapter06.tex ESP32-C6 software analysis
Chapters/Chapter07/Chapter07.tex Nexys A7 hardware analysis
Chapters/Chapter08/Chapter08.tex Conclusion (not yet written)
Appendices/AppendixA.tex        Experimental records and reproducibility
Bibliography/Bibliography.bib   Existing references
Bibliography/IEEEtran.bst       Numeric IEEE bibliography style
Images/                        Architecture/security figures and IITG logos
Images/ESP32/                  Copies of the software-analysis plot assets
Missing_Styles/                Vendored template/package dependencies
backups/                       Original IEEE-manuscript snapshot
```

Chapter numbering is Arabic, with sections such as 4.1 and subsections such as
4.2.1. Front matter uses lower-case Roman page numbers; main matter starts at
page 1. Figures, tables, equations and algorithms are numbered by chapter.
Chapter references replace the former references to journal sections.

The former flat source filenames (`security.tex`, `software-analysis.tex`, etc.)
and `refs.bib` are symbolic links to their canonical chapter/bibliography files,
so existing IDE tabs still edit the actual thesis source. Edit either location,
not a second independent copy. The existing `images/` directory is retained;
the thesis uses the assets under `Images/`.

## Metadata and unfinished pages

Current cover details: Title; Kaushal Ramesh Shinde; 254101020; Master of
Technology (M.Tech.); Computer Science and Engineering; supervisor Sukumar
Nandi. November 2026 is the editable submission date. All values are centralized
in `Config/ThesisDetails.tex`.

Declaration and certificate are draft pages awaiting approved wording and
signatures. Acknowledgements and publication entries have not been supplied.
The old conclusion was empty and remains unwritten. No signatures or approvals
have been invented. The abstract summarizes the existing results.

## Original paper backup

`backups/ieee-paper-before-iitg-20261111.zip` contains the paper folder as it was
before conversion, including the IEEE source and compiled PDF. It does not
modify or overwrite any experimental run data. The archive's original software
figures reference the graph directory elsewhere in this repository.

See `TEMPLATE-SOURCE.md` for upstream provenance and dependency notes.
