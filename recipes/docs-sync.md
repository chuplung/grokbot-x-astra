---
title: Bring the docs back in line with the code
trigger: GitHub, a PR is merged into main
mode: write
deliver: draft PR
---
The merged PR is in the <stdin> block, or use the last commit if it is empty.

1. Find docs, READMEs, docstrings, examples and config samples that describe what
   changed.
2. Update only what is now wrong. Keep the existing tone and format.
3. Run any doc build or example check the project has. Don't commit or push.

End with DONE, UPDATED (files), and STILL WRONG (anything you could not fix).
