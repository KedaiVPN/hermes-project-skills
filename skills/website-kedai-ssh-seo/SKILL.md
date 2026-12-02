---
name: website-kedai-ssh-seo
description: Use when modifying Kedai SSH website SEO or routing.
---

# Kedai SSH SEO & Routing

## Critical Facts
- **Official domain**: `https://kedaissh.com` (no hyphen, never `kedai-ssh.com`) in canonical, Open Graph, sitemap, robots.txt, JSON-LD.
- **Frontend**: React/Vite SPA. `src/components/SEO.tsx` uses `react-helmet-async` for client-side metadata. This does not make HTML available to crawlers that don't execute JS — articles may not index if they're purely client-rendered via API fetch.
- **SEO Component**: Import `SEO` from `@/components/SEO` and mount inside component JSX. Provide `title`, `description` (optional), and `canonical` props. Default OG image is `/og-image.jpg` (1200×630 JPEG, 68.2 KB).

## Indexing Diagnostics
- `/tutorials` list and `/tutorials/:slug` detail routes: verify `ArticleDetailPage.tsx` renders `<SEO />` with dynamic title/description, and that canonical matches the live URL.
- Private routes (Dashboard, Profile, transaction results, 404): should use `noindex` to avoid wasting crawl budget. Distinguish from public public-facing content needing `index`.
- Sitemap (`backend/routes/sitemap.js`) must include all routes intended for Google. Manual submission to Google Search Console may be required after domain/canonical changes.
- Client rendering delay: if an article is published but not immediately indexed, crawlers may have fetched it before data arrived. Check live HTTP response times and JS execution timing.

## Verification Workflow
1. Edit halaman / route, import `SEO`, mount with props.
2. For website-kedai-ssh changes on this server, perform syntax-only verification and diff review; do not run builds or launch the application unless the user explicitly changes this constraint. Parse edited TS/TSX with the installed TypeScript ESLint parser (JSX enabled), and report this as syntax verification, not a full typecheck or runtime test.
3. Check `git diff` for actual `<SEO />` JSX rendered (not just import).
4. Do not commit or push temporary test files or scratch harnesses (`tests/`, `*.test.*`).
5. Push to GitHub.
6. Pull and rebuild on VPS (`git pull origin main && npm run build`).
7. Test live URL in browser and view-source to verify meta tags in HTML (not just JS-rendered).
8. Submit URL to Google Search Console for immediate crawl if urgent.

## Recent Changes (commit history)
- **b052d43**: 23 pages given `<SEO />` (About, Login, Privacy Policy, Topup, Config Generator, Bug Injector, etc.)
- **e52bdaa**: Fixed domain URLs from `kedai-ssh.com` → `kedaissh.com`
- **1bb146a**: Added custom `public/og-image.jpg` (1200×630, 68.2 KB JPEG)
