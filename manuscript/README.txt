LaTeX source for
"The Repair Illusion: Selection and Heterogeneity in the Effect of CI Configuration Changes"
Huo Yuanzhi, Wei Chuanhao, Wu Bin, You Sicong

CONTENTS
  main.tex              main file (IEEEtran, journal option)
  01_intro.tex          sections, included by main.tex
  02_related.tex
  03_data.tex
  04_design.tex
  05_results.tex
  06_discussion.tex
  07_conclusion.tex
  refs.bib              bibliography database
  main.bbl              compiled bibliography (already generated)
  IEEEtran.cls          class file, version 1.8b, included for completeness
  fig_*.pdf             five vector figures

COMPILING
  pdflatex main
  bibtex   main      (optional: main.bbl is already included)
  pdflatex main
  pdflatex main

  Tested with TeX Live 2025 and pdfLaTeX. The document compiles to 12 pages.
  All files are flat in one directory, so the package also compiles if your
  system unpacks it without preserving subdirectories.

NOTES
  - The bibliography style is IEEEtran.bst, part of standard TeX distributions.
  - All figures are vector PDF (Type 42 fonts, no bitmaps).
  - The compiled PDF is uploaded separately to the submission system.

CONTACT
  Huo Yuanzhi, yuanzhihuo@haust.edu.cn
