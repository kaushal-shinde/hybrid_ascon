# Local measurement archive

Raw traces and large measurement files are stored locally in
`local-measurement-archive/`, preserving their original directory paths.
This folder and the original-path symbolic links are excluded from Git.
Analysis scripts on this machine can continue to use the original paths.
A fresh GitHub clone contains code, reports, plots and result tables, but
requires a separate copy of the archive to rerun raw-trace analysis.

`local-measurement-archive-manifest.json` records the original path, archive
path, byte count and SHA-256 checksum of every moved file. To restore the
original layout on another machine, copy each archived file to its
`original_path`, or recreate the same local symbolic links.

Python virtual environments and bytecode caches remain on this machine but
are excluded from version control. Recreate environments using the project's
requirements files when setting up a fresh clone.

Before publication, the original local commit history was preserved on the
local branch `backup/before-measurement-archive-20261114`. Do not push this
backup branch: it contains the large raw datasets. The unpublished changes
were consolidated into a clean publication commit based on the existing
GitHub master commit; the previously published history is preserved.
