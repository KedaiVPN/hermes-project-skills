---
name: reusable-components-fullstack
description: "Use when extracting components. Build reusable, styled UI."
---

# Reusable Components (Full-Stack)

When building UI that appears on multiple pages (headers, menus, modals), extract to a component file from the start rather than duplicating inline JSX. This ensures consistency and simplifies future changes.

## Procedure

1. **Identify the reusable need**
   - Which pages or sections need this component?
   - Is it a UI pattern (header, menu, modal) used more than once?

2. **Create component file**
   - Place in `src/components/<ComponentName>.jsx`
   - Include `import` for dependencies (lucide-react icons, useState, etc.)
   - Export named function (not default)
   - Accept props for behavior (onLogout, activeMode, etc.)

3. **Style in a companion .css file**
   - Create `src/components/<ComponentName>.css` in the same directory
   - Import it at the top of the component JSX
   - Reference existing UI patterns in the same codebase or related projects for consistency (e.g., if the site uses a menu component elsewhere, adapt that style rather than inventing new)

4. **Import in all pages that need it**
   - Import the component in every file (page, layout, entry point) that renders it
   - Verify it appears correctly on each page
   - If the component has conditional behavior (active state, role-based visibility), pass the right props

5. **Test across pages**
   - Open each page that uses the component
   - Verify appearance matches expectations
   - On mobile: check responsive behavior (hamburger menu, stacking, etc.)
   - Hard refresh (`Ctrl+Shift+R` / `Cmd+Shift+R`) to clear CDN cache if styling doesn't appear

6. **Commit to feature branch**
   - Stage only the component files: `git add src/components/<Name>.*`
   - Commit with descriptive message: `feat: add <Name> component`
   - Push to feature branch

7. **Verify in staging**
   - Deploy feature branch to staging
   - Open each page and confirm component renders and behaves correctly
   - Check mobile responsiveness and interactions (clicks, hovers)

8. **Merge to main and deploy**
   - After staging verification passes, merge feature branch to main
   - Trigger production build and deployment
   - Spot-check live site to confirm component is active

## Pitfalls

**CSS changes don't appear after rebuild** — Verify the CSS file is imported in a component that is actually used in the app. If the component is not imported anywhere, or only imported in an unused code path, the CSS won't be bundled. Check the entry point (main.jsx or index.js) and trace which pages are actually rendered. Use Vite's build output to see which files are included.

**Multiple components doing the same thing** — Extract to a single reusable component before adding to a second page. Duplicating inline JSX leads to inconsistency and forces future changes in multiple places. The first time you need it twice, extract it.

**Styling inconsistent across instances** — Reference existing patterns in the same codebase (or the same organization's related projects) rather than inventing new styling. If a menu exists elsewhere, adapt that CSS instead of creating a new menu style. This avoids visual fragmentation and reduces decision overhead.

**Mobile menu works on desktop view** — Use a media query to hide desktop nav and show hamburger menu only on small screens. Test at breakpoint (typically <768px) to verify the toggle works and menu slides down.

**Component props cause re-renders or missing data** — Pass all required props (e.g., onLogout, managementMode) from every page that uses the component. If a page doesn't pass a prop, the component may not behave correctly. Test all code paths that render the component.
