---
name: visual-qa
description: "Automated visual QA workflow for frontend/UI changes before opening a PR. Checks desktop and mobile layouts, console errors, contrast, overflow, and interactive states."
---

# Visual QA (Pre-PR Frontend Gate)

Run this check whenever a change modifies pages, components, styles, or layouts. Never ship UI changes based only on unit tests or typechecks.

## Steps

1. **Start the app locally** (or point at the preview URL) and verify the changed route(s) load with HTTP 200 and zero uncaught runtime errors.
2. **Inspect at two viewports:**
   - **Desktop:** `1440×900`
   - **Mobile:** `390×844`
3. **Check the 6 visual failure modes:**
   - **Overflow / clipping:** horizontal scrollbars, truncated buttons/labels, overlapping cards or modals.
   - **Console & network:** zero unhandled JS console errors, React hydration warnings, or unexpected 4xx/5xx API/asset requests.
   - **Typography & contrast:** readable text contrast on both light/dark surfaces, consistent heading hierarchy, no raw unstyled elements.
   - **Interactive states:** test hover, focus, empty state, loading state, and error state on touched components.
   - **Images & icons:** no broken `<img>` tags, stretched aspect ratios, or missing SVGs.
   - **Design alignment:** confirm spacing, palette, and component craft match `ui-ux-pro-max` / `design-system` guidelines (no generic unpolished boilerplate).
4. **Fix & re-verify:** If any visual defect is found, apply `size-rule` (fix small CSS/layout tweaks directly, or delegate larger UI rewrites to `worker.py` with `ui-ux-pro-max`), then re-capture and confirm the fix.
5. **Report:** Include a one-line `Visual QA: PASS (desktop + mobile, 0 console errors)` note in the PR description.
