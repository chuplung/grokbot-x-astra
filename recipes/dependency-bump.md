---
title: Make a dependency update pass
trigger: GitHub, a Dependabot or Renovate PR fails CI
mode: write
deliver: commits pushed to that PR after you agree
---
A dependency update broke the build. The PR title and the CI log are in the <stdin> block.

1. Read the package's changelog or release notes for the versions in between.
2. Change our code for the breaking changes. Don't pin the old version back.
3. Run the tests. Don't commit or push.

End with DONE, BREAKING (what changed upstream), FIX, TESTS.
