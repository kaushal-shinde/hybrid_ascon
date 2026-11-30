#!/usr/bin/env bash
# Build the IITG thesis; keep main.pdf available for existing editor links.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export TEXINPUTS=".:./Missing_Styles//:${TEXINPUTS:-}"
pdflatex -interaction=nonstopmode -halt-on-error IITG_Thesis.tex
bibtex IITG_Thesis
pdflatex -interaction=nonstopmode -halt-on-error IITG_Thesis.tex
pdflatex -interaction=nonstopmode -halt-on-error IITG_Thesis.tex
cp -- IITG_Thesis.pdf main.pdf
