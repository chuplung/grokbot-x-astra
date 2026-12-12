---
title: Accessibility check on UI changes
trigger: GitHub, a PR is opened that touches UI files
mode: read
deliver: review comment on the PR
---
Review the UI changes on this branch against WCAG 2.2 AA: images without alt text,
buttons and links without accessible names, form fields without labels, color contrast
set in code, focus traps, keyboard-only use, headings out of order, motion without a
reduced-motion option.

List each problem with path:line, who it affects, and the fix. Don't change any file.
