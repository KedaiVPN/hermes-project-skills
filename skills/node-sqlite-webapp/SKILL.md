---
name: node-sqlite-webapp
description: Build small Node web apps with node:sqlite, auth, xls.
---

# Node.js + built-in SQLite web app

Stack for landing pages with data collection + a login-protected admin panel, with **no native
compilation** (no better-sqlite3, no Python build tools) and no ORM.

## When to use

- Public form/page that stores submissions
- Admin dashboard behind a login to view/export those submissions
- Any small internal CRUD app
- Deploy target is a plain VPS where `npm install` must just work

If the project needs migrations, relations, or concurrent writers beyond a single process,
reach for a real ORM/Postgres instead.

## The stack

- **Node >= 22.5** for `node:sqlite` (`DatabaseSync`) — no native build step, no `better-sqlite3`
- `express` + `cookie-parser` + `dotenv`
- `exceljs` for `.xlsx`, `xlsx` (SheetJS) for `.xls`
- Plain HTML/CSS/JS frontend served from `public/` — no build tooling
- Set `"type": "module"` in package.json and use ESM

## Setup

```bash
mkdir app && cd app
npm init -y
npm install express cookie-parser dotenv exceljs
npm install https://cdn.sheetjs.com/xlsx-0.20.3/xlsx-0.20.3.tgz
```

Use the SheetJS **CDN tarball**, not the npm-registry `xlsx` package: the registry version is
stuck at 0.18.5 with a known high-severity prototype-pollution advisory, and only 0.20.x
writes true BIFF8 `.xls`.

Then set `"type": "module"` and `"engines": { "node": ">=22.5.0" }` in package.json.

Verify `node:sqlite` exists before building on it:

```bash
node -e "const {DatabaseSync}=require('node:sqlite'); new DatabaseSync(':memory:').exec('CREATE TABLE t(x)'); console.log('ok')"
```

## Project layout

```
src/server.js      routes + validation + startup
src/db.js          schema, PRAGMA, prepared statements
src/auth.js        session sign/verify, credentials, requireAdmin middleware
src/xls.js         workbook builders
test/e2e.js        assertion script against a running server
public/index.html  landing
public/admin/      login.html + dashboard.html
public/assets/     style.css, admin.css, *.js
data/              sqlite file (gitignored)
```

## Schema rules

- `UNIQUE COLLATE NOCASE` on any email column — stops `Foo@x.com` / `foo@x.com` double entries
- Store timestamps as `TEXT DEFAULT (datetime('now','+7 hours'))` for a fixed local zone,
  and render with an explicit `timeZone` in `toLocaleString`
- `PRAGMA journal_mode = WAL` and `PRAGMA foreign_keys = ON` at startup
- Index the column you sort by (`created_at DESC`)
- Keep a separate audit table for login attempts (username, ip, ua, success, timestamp) —
  cheap to add and invaluable when something looks wrong

## Query rules

1. **Prepared statements only.** `db.prepare(...).all(...)` / `.run(...)`.
2. **Whitelist sortable columns** before interpolating into `ORDER BY`:
   ```js
   const SORTABLE = new Set(['id','email','created_at']);
   const key = SORTABLE.has(req.query.sort) ? req.query.sort : 'id';
   const dir = String(req.query.dir).toLowerCase() === 'asc' ? 'ASC' : 'DESC';
   ```
   Never trust `req.query.sort` — `ORDER BY` can't be parameterised, so the whitelist *is* the fix.
3. **Filter/sort/paginate in SQL, not in JS.** Build a `WHERE` from `?` placeholders, run a
   matching `COUNT(*)` for the total, then `LIMIT ? OFFSET ?`. Do not `.all()` everything and
   `Array.prototype.filter` — that breaks past a few thousand rows and hides the real query.
4. **Honour `per_page` as requested** (floor 1, cap ~500). Silently clamping to a different
   value makes callers think their parameter worked.
5. `COUNT(*)` needs the same `WHERE` and params as the data query — build them once, reuse.

Useful date filter (works with TEXT timestamps): `date(created_at) >= date(?)`.

## Auth: session cookie signed with HMAC

No session store needed. Sign a base64url JSON payload with `crypto.createHmac('sha256', SECRET)`
and compare with `crypto.timingSafeEqual`; put `exp` in the payload and enforce it on verify.

Cookie options that matter:

```js
{ httpOnly: true, sameSite: 'lax', secure: isHttps, maxAge, path: '/' }
```

Derive `secure` from `req.secure || req.headers['x-forwarded-proto'] === 'https'` with
`app.set('trust proxy', true)`.

Compare credentials with `timingSafeEqual` on equal-length padded buffers, and guard it in
try/catch — it **throws** on length mismatch, and an exception there must mean "denied",
never "allowed".

### The API-vs-page redirect trap

`requireAdmin` must return **401 JSON for `/api/*`** and only redirect HTML navigations:

```js
if (req.path.startsWith('/api/') || req.xhr || req.headers.accept?.includes('application/json'))
  return res.status(401).json({ success: false, message: 'Silakan login terlebih dahulu' });
return res.redirect('/admin/login.html?reason=unauthorized');
```

Without this, `fetch` follows the 302 to the HTML login page, `res.ok` is `true`, and
`res.json()` throws — the dashboard shows a bogus error instead of bouncing to login.

## Excel export

Offer **both** formats:

- `.xlsx` — ExcelJS. Merge a title row + a "total / exported at" row above the header,
  freeze panes (`views: [{ state: 'frozen', ySplit: 3 }]`), set `ws.autoFilter` on the header row.
- `.xls` — SheetJS `XLSX.write(wb, { bookType: 'biff8', type: 'buffer' })`.

Send the buffer with `res.end(buf)` and set `Content-Disposition: attachment; filename=...`.

**Do not fake `.xls` with HTML/SpreadsheetML markup.** It opens, but Excel shows a
"file format and extension don't match" warning. Verify the real thing instead:

```bash
xxd file.xls | head -1   # must start with d0cf11e0a1b11ae1 (OLE2)
file file.xlsx           # "Microsoft Excel 2007+"
```

## Security checklist

- Credentials and `SESSION_SECRET` in `.env` only; ship `.env.example`; gitignore `.env`
- `.env` login default exists so first run works — document loudly that it MUST change
- Escape every DB value rendered into HTML (`&<>"'` before insertion, or build DOM nodes)
  — covered by the XSS test below
- Truncate every input server-side (`clean(v, max)`) regardless of client `maxlength`
- Cap the JSON body (`express.json({ limit: '256kb' })`)
- `app.disable('x-powered-by')`, `noindex, nofollow` on admin pages
- Store user input raw; escape at render time. Don't mangle data on write.

## Validation

Validate on both sides with the same rules, but treat the **server as authoritative**:
client validation is UX, server validation is correctness. Return a per-field `errors` object
so the form can highlight the exact input:

```js
return res.status(422).json({ success: false, message: '...', errors: { email: '...' } });
```

Distinguish these status codes so the UI can react differently:
`422` = invalid fields, `409` = duplicate (include `duplicate: true`), `401` = bad login,
`400` = missing required, `201` = created.

## Testing

Write `test/e2e.js` — plain `fetch` assertions, no framework, exits non-zero on failure.
Test against a **running** server so you exercise the real HTTP layer. Cover:

1. Every static asset path returns 200 and unknown routes 404
2. Each validation rule rejects (non-matching domain, short name, bad phone, empty payload)
3. Duplicate rejected **including different capitalisation**
4. Admin API returns **401** without a session; wrong password issues no cookie
5. Pagination actually limits rows; sort order verified by comparing to a JS sort
6. SQL-injection-shaped `sort`/`q` values fall back safely instead of erroring
7. Export magic bytes: `d0cf11e0a1b11ae1` for `.xls`, `504b` for `.xlsx`
8. Delete succeeds then 404s; access after logout is 401

**Make every test-fixture unique** (`e2e.${Date.now()}@gmail.com`). A fixed address makes the
second run fail on the duplicate check and looks like a product bug when it isn't.

Then verify in a **real browser** — the HTTP tests can't see layout, JS errors, or XSS:

```python
js("window.__errs=[]; window.addEventListener('error', e => window.__errs.push(e.message));")
# ...exercise the page...
js("JSON.stringify(window.__errs)")            # must be []
```

- Audit computed styles to prove the stylesheet applied (`getComputedStyle(el).paddingTop !== '0px'`)
- Detect overlap/overflow by comparing `getBoundingClientRect()` of siblings and
  `documentElement.scrollWidth > innerWidth`
- Submit an XSS payload, then assert **0** injected `img`/`svg`/`script` under the table and
  that the cell `textContent` holds the literal string
- Mobile: `cdp('Emulation.setDeviceMetricsOverride', width=390, height=844, mobile=True)`,
  re-check overflow, then `cdp('Emulation.clearDeviceMetricsOverride')`

## CDN deployment traps (Cloudflare & friends)

Two failure modes that are invisible on localhost and will bite on the first real deploy.

### 1. A CDN will cache your export endpoints by file extension

Cloudflare's default cache rules key on **file extension**. `/api/admin/export.xls` is treated
as a static asset, edge-cached, and the cached copy is then served to **anonymous** visitors —
because a cache HIT returns the stored body without ever touching your `requireAdmin` middleware.
One admin clicking Download exposes every email in the database to the public internet.

Symptoms: `cf-cache-status: HIT` plus `cache-control: max-age=14400` on a route that should
be `no-store`, and the body arriving as a spreadsheet instead of a 401 JSON error.

Fix — do **both** halves:

1. **Serve exports from extensionless paths** so no extension rule can match:
   ```js
   // /api/admin/export/xls  ->  rewrites to the real handler
   app.use((req, res, next) => {
     const m = /^\/api\/admin\/export\/(xlsx|xls|csv)$/.exec(req.path);
     if (m) req.url = `/api/admin/export.${m[1]}`;
     next();
   });
   ```
   Point the UI at the extensionless URLs. Keep the dotted routes working for compatibility.
2. **Mark the whole `/api` surface uncacheable**, so a CDN that ignores extension rules still
   refuses to store it:
   ```js
   app.use('/api', (req, res, next) => {
     res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, private, max-age=0');
     res.setHeader('CDN-Cache-Control', 'no-store');
     res.setHeader('Cloudflare-CDN-Cache-Control', 'no-store');
     res.setHeader('Vary', '*');
     next();
   });
   ```
   Add `Cache-Control: no-store, private` directly in the export handlers too (defence in depth)
   — with `express.static` and `sendFile` also in play, one place is easy to miss.

Verify with `cf-cache-status: DYNAMIC` and an unauthenticated request returning **401 JSON**.

**An already-cached object cannot be fixed by deploying.** The edge keeps serving its stale
copy until the TTL expires or you purge it. Purge needs API/dashboard access — if you have no
Cloudflare token, say so and hand the user the purge step instead of declaring it resolved.
Also check what actually leaked and report the scope.

### 2. Proxy SSL mode needs a real listener on 443

With Cloudflare in **Full** SSL mode, HTTPS requests arrive at origin:443. If nothing listens
there, the user gets **HTTP 522** — while plain `http://` on port 80 works fine. That asymmetry
makes it look like a DNS or firewall problem, so check the listening socket first:

```bash
ss -tln | grep ':443'    # empty output = this is the 522 cause
```

Fix: `certbot --nginx -d domain.tld --agree-tos --register-unsafely-without-email --non-interactive`
(HTTP-01 validation succeeds even when the domain sits behind the Cloudflare proxy, since port 80
passes through). Confirm `curl -I https://domain.tld/` returns 200, not just that nginx config tests fine.

### Deploy checklist for a proxied VPS

- `curl -s https://api.ipify.org` — confirm the origin IP actually backs the DNS record
- Nginx vhost with `proxy_set_header X-Forwarded-Proto https` when the CDN terminates TLS,
  otherwise the `secure` session cookie is never set and login silently fails to persist
- `app.set('trust proxy', true)` so `X-Forwarded-For` yields the real client IP, not the proxy's
- systemd unit with `Restart=always` + `systemctl enable`, so it survives a reboot
- Re-run the HTTP test suite against the **public URL**, not localhost, with
  `BASE_URL=https://domain.tld` — that is the only way these two traps surface

## Real screenshots as landing-page assets

When the user sends app screenshots to use as marketing art:

- **Crop the phone status bar** before cropping anything else — carrier/battery/time in a
  screenshot looks broken inside a marketing frame.
- **Convert to WebP at 2× the display size.** A screenshot rendered in a 280 px mockup needs
  ~576 px wide, not its native 1152+. Eight assets went from ~5 MB PNG to ~276 KB.
- **Set explicit `width`/`height` on every `<img>`** so the layout doesn't reflow on load.
- **Lazy images are 0×0 until scrolled to.** `naturalWidth > 0` checks report failure for
  every below-the-fold image; scroll the whole page (`window.scrollTo` in steps, let lazy
  loading fire) before asserting that all images loaded.
- **Split collages first.** A "photo of a woman" may be a 2×2 grid of four poses; slice it
  (`im.crop()` on the quadrant boxes) and verify each panel individually before picking one.
- **Confirm what each image actually is before wiring it in.** OCR is not enough — it silently
  returns nothing for a photo. Use a vision model (see below) to tell a portrait from a screen.

### Seeing images when your own model has no vision

`vision_analyze` can be inert depending on the active model. Two working alternatives:

1. **`delegate_task` with `images: [path]`** — the child gets the pixels on its first turn
   even when the parent can't see them.
2. **Call a local OpenAI-compatible vision endpoint directly** (e.g. a gateway already running
   on the box) with base64 `image_url` content parts, reading the bearer key from wherever that
   service stores it. Budget plenty of `max_tokens`: reasoning models spend most of the reply
   on hidden reasoning, and a low cap truncates the visible answer mid-sentence — which reads
   like a failed request rather than a short one.

Ask a **narrow** question ("is this a person or a screenshot? any defect?") and cap the answer
("under 130 words"), or the model returns an essay instead of a verdict.

## CSS pitfall: `border` breaks `aspect-ratio`

An element with both `aspect-ratio` and `border` under `box-sizing: border-box` is sized on the
**border box**, so the content box is `width - 2*border` and the rendered ratio no longer matches
the image's. The image then `object-fit: cover`s and silently crops a percent or two off the
sides — invisible by eye, obvious once measured.

Use a spread `box-shadow` ring instead, and it goes away:

```css
.shot-frame { aspect-ratio: 576 / 1218; box-shadow: 0 0 0 7px #0b1220, 0 14px 38px rgba(0,0,0,.18); }
```

Verify numerically rather than visually:

```js
const fr = frame.getBoundingClientRect(), img = frame.querySelector('img');
Math.abs((img.naturalWidth/img.naturalHeight) - (fr.width/fr.height))  // want ~0
```

### Screenshots of a real app usually contain the developer's test data

Marketing screenshots are taken from a dev/staging build, so the store name is often
**"test toko"**, the employees are **"test"** / **"karyawan aja"**, and headline figures read
**Rp 0**. Publishing that on a landing page is a credibility hit that no amount of layout polish
fixes — and `alt`/caption text you write by eye will happily claim numbers the screenshot does
not show.

Always read the pixels before wiring an image in. For each candidate assert against real OCR
text (not a visual glance):

```bash
# drop the android status bar first, it only adds noise
python3 -c "from PIL import Image;i=Image.open('s.jpg');i.crop((0,62,i.width,i.height)).save('/tmp/o.png')"
tesseract /tmp/o.png - -l ind+eng --psm 6 | grep -icE '\btest\b|rp ?0\b'
```

Then **audit the bytes the browser actually receives**, not the source file — fetch the deployed
URL and OCR that, so a stale asset or wrong mapping can't slip through:

```bash
curl -s -o live.webp https://site/assets/img/shot-x.webp   # OCR this copy
```

Also make captions state only what is demonstrably on screen: if a screenshot shows a search
box and pagination, do not write "filter per kasir". Pick a different screenshot (or drop the
figure) rather than shipping a claim the image contradicts.

### Verify against the file the visitor receives

Static assets are the one place where what you edited and what users get can differ silently —
browser cache, CDN cache, and a stale deploy all present the same symptom. Confirm on every
layer before debugging code:

```bash
curl -s http://127.0.0.1:3000/assets/app.css | grep -c 'new-rule'   # origin
curl -s https://site.tld/assets/app.css | grep -c 'new-rule'        # through CDN
```

If `getComputedStyle` disagrees with both, it is the **browser** cache — re-test with
`cdp('Network.setCacheDisabled', cacheDisabled=True)`.

### Turning a supplied logo image into web assets

Users send a logo as a screenshot or JPG on a **solid background** — treat it as a source, not a
finished asset. Work through these in order:

1. **Read what it actually is before sizing it.** A "logo" is often a *lockup* (symbol stacked
   above a wordmark) with a landscape ratio, not a square icon. Check the ratio and locate the
   text: `tesseract logo.jpg out --psm 11 tsv` gives per-word bounding boxes, so you can see
   whether there is a wordmark and where it sits. Confirming this early prevents the most common
   mistake below.
2. **Never force a non-square logo into a square box.** `width: 34px; height: 34px` on a
   1.25:1 lockup distorts it; `object-fit: contain` then letterboxes it invisibly. Set one axis
   (`height: 34px; width: auto`) and verify the distortion is zero:
   ```js
   Math.abs((img.naturalWidth/img.naturalHeight) - (r.width/r.height))  // want ~0
   ```
3. **A wordmark inside the image is unreadable at navbar size.** A wordmark occupying ~30% of a
   lockup is ~1.8 px tall at 34 px — a smear. If the markup already renders the brand name as
   text next to the logo, crop the image down to the symbol and let HTML render the word. This
   also fixes the duplicate-name bug (same name once as pixels, once as text).
4. **Split a lockup with a measurement, not a guess.** Scan rows for the longest contiguous run
   of the logo colour; the signboard is where the run jumps (e.g. 62 px → 310 px). Crop above
   that row for the symbol.
5. **Key the background out by luminance.** Sourced from JPEG, the "transparent" area is a solid
   tint (sample a corner to get it). Build alpha from luminance and flatten colour to the
   artwork's own colour — no halo, clean anti-aliased edges:
   ```python
   a = (BG_LUM - lum) / (BG_LUM - DARK_LUM)   # BG_LUM from a corner, DARK_LUM from the artwork
   out[x,y] = (R,G,B, int(round(clamp(a)*255)))
   ```
   Never key with a hard colour-distance threshold — it leaves white fringing on the anti-aliased
   edge that shows as a halo on a coloured navbar.
6. **Match the asset's alpha to its container.** A version without an alpha channel must not go
   somewhere that expects transparency (a mark pasted onto a white card). Keep both variants and
   pick deliberately per usage.
7. **Keep the un-keyed version for favicons.** A small favicon of a keyed mark can look hollow;
   it may read better on its original tinted plate.

Then update **every** surface, not just the navbar — grepping only for `.brand-logo` misses admin
pages that use a different class. Check: nav, footer, admin login, admin dashboard, all
`rel="icon"` links, `apple-touch-icon`, `og:image`, plus `favicon.ico` at the web root. After
rewriting the markup, grep every `/assets/...` reference and assert each file exists — deleting a
superseded logo leaves 404s otherwise. Re-verify in the browser that the served image still
matches its natural ratio.

### A raster logo has a floor — know when to stop polishing

A JPEG logo (say 800×642) has no vector data. Keying, de-speckling and downscaling will make it
respectable at the size it is *displayed*, but it will never survive magnification. Recognise
the limit instead of looping on it:

- Judge the asset **at its rendered size**, not zoomed. A 3×-or-more magnification shows pixel
  steps that no one sees at 26 px — chasing them wastes calls and cannot succeed.
- If a reviewer keeps reporting "jagged / pixelated", check you aren't feeding a magnified crop.
  Send the browser screenshot at the site's real device-pixel-ratio and crop that.
- When the source is genuinely low-res, say so and offer the real fix: redraw as SVG, or ask the
  user for a vector/higher-res original. Do not pretend a resample made it crisp.

### Two-tone artwork: blend at the seam, don't threshold it

Hard-thresholding a two-tone logo knocks a visible notch out of any curved seam (an awning's
scalloped edge meeting a dome, say) — the anti-aliased pixels between the tones all land on one
side. Ramp the colour instead of stepping it:

```python
t = (v - (T_MID - T_HALF)) / (2 * T_HALF)      # 0 at navy, 1 at light
col = tuple(round(NAVY[i]*(1-t) + LIGHT[i]*t) for i in range(3))
```

Also resample **up ~3× first**, median-filter the alpha to kill JPEG speckle, then downscale to
final size — the downscale averages the edge into one clean anti-aliased pixel. Below a few
rendered pixels the notch stops mattering; don't try to "fix" structure that small.

### Report honest limits of the source

If in doubt about which of two sources to use, measure rather than guess: compare key counts
(e.g. distinct colours, intermediate-alpha ratio) and inspect both. And when a reviewer says
something is "too big", treat scale as the fix before assuming the artwork is wrong — check the
rendered box against the adjacent text size first.

### Replacing an asset? Change its URL, not just its bytes

Static assets behind a CDN get long-lived `Cache-Control` (e.g. `public, max-age=14400`) even
when HTML is `no-store`. Overwriting `logo.png` in place then leaves returning visitors on the
**old image for hours**, while the origin serves the new one — so `curl`/`md5sum` confirm the
replacement and the user still reports "it didn't change". Never assume the user is wrong:
verify with bytes first, then check the cache headers.

- Append a version query: `logo.png?v=2` — bump it on every asset change. Cheap and immediate.
- Or rename the file (`logo-mark-2.png`), which sidesteps caches entirely.
- Apply the same version to **every** reference: inline `<img>`, CSS `url()`, `og:image`,
  and any admin page. `grep -rn 'logo-mark.png"'` (note the closing quote) to catch strays.
- Proving which asset a client really has: sample the artwork colour instead of trusting the
  filename. Measure the screenshot's pixels against the old and new brand colour and report the
  nearest match — a 98% match to the old navy is conclusive.
- When two similar colours are involved, compare **squared distance to each candidate** and
  count winners; a symmetric tolerance band will match both and tell you nothing.

### `minmax(310px, 1fr)` overflows phone-width viewports

`repeat(auto-fit, minmax(310px, 1fr))` sets a **hard** 310px track minimum. On a 320px screen
the available width is 320 − 40 (wrapper padding) = **280px**, so the track overflows by 30px,
the document's `scrollWidth` grows, and **everything fixed or full-width inherits the overflow**
— a `position: fixed` header stretches to the bloated width and its right-hand content (the CTA)
slides off-screen. The visible symptom ("the header text is pushed right on mobile") points away
from the real cause, so measure before editing the header.

Fix — cap the track floor to the container:

```css
/* before */ grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
/* after  */ grid-template-columns: repeat(auto-fit, minmax(min(310px, 100%), 1fr));
```

Grep **every** `minmax(` in the sheet — the culprit is often a section nowhere near the symptom.
`html, body { overflow-x: hidden }` hides the scrollbar but does **not** stop the width bloat.

Diagnosing a horizontal-overflow complaint: at the reported width, walk all elements and list
those with `rect.right > document.documentElement.clientWidth` or `rect.left < 0`. A `position:
absolute` decorative glow (e.g. `left: -160px`) is usually innocent since an ancestor clips it;
fix the real offender rather than wrapping everything in `overflow: hidden`.

### Sizing a logo so it can never outgrow its header

Give the mark a `height` plus `max-width` cap, never a bare fixed size; then scale both down at
small breakpoints alongside the brand text. Re-check at **320px**, the narrowest real phone:

```css
.brand-logo { height: 22px; max-width: 40px; width: auto; object-fit: contain; }
@media (max-width: 420px) { .brand-logo { height: 18px; max-width: 32px; } }
@media (max-width: 340px) { .brand-logo { height: 16px; max-width: 28px; } }
```

As a rule of thumb a nav mark around **6–7% of the header's content width** (≈20px on a 320px
screen) reads as balanced. When told "too big", re-check **which stylesheet the visitor actually
received** before resizing again — a stale cached CSS keeps serving the old size.

### Brand-mark colour on a new background: measure before shipping

Changing a section's background (e.g. a footer to a brand green) silently breaks the dark logo
sitting on it. Compute the contrast ratio first — a dark navy mark on a mid-dark green is often
**~1.3:1**, i.e. effectively invisible:

```python
lum = lambda c: sum(k * (v/255/12.92 if v/255 <= 0.04045 else ((v/255+0.055)/1.055)**2.4)
                   for k, v in zip((0.2126, 0.7152, 0.0722), c))
ratio = (max(lum(a), lum(b)) + 0.05) / (min(lum(a), lum(b)) + 0.05)
```

When the user says **"don't change the logo's colour"**, that ruling out `filter: brightness(0)
invert(1)` (which flattens the mark to a solid silhouette). The usable moves, in order:

1. Keep the mark as-is and lighten the surrounding text to carry readability.
2. Give the logo a light rounded plate behind it so the dark artwork reads.
3. Change the background itself — but confirm with the user, since they may have picked it deliberately.

Newly dark backgrounds drag body text below 4.5:1 too (`--slate-400` on `#1d5041` ≈ 3.6:1).
Lighten copy to something like `#cbd5e1` (~6.2:1) and re-check every descendant that overrode
`color`. Also watch the **junction** with the neighbouring section: a gradient ending near the new
colour makes the two blocks merge, so either darken one or add a hairline border.

### `display: grid` on a modal silently defeats the `hidden` attribute

A modal styled `display: grid` (or `flex`) **never honours `hidden`**. Author styles beat the UA
stylesheet regardless of specificity, so the bare `[hidden] { display: none }` rule loses and the
modal is visible from first paint. With `position: fixed; inset: 0` it also swallows every click,
so the page looks frozen and no button works — the user reports "the popup won't close".

```css
.adm-modal       { display: grid; }        /* breaks hidden */
.adm-modal[hidden] { display: none; }      /* restore it — the real fix */
```

Always pair an attribute-driven visibility toggle with a `[hidden]` rule for any element that
sets its own `display`. Grep the sheet for other toggled elements that set `display` — a spinner,
toast or alert that sets `display` will have the same latent bug even while it looks fine.

Guard the JS too, so a mis-set modal can never trap the user:

- Route every exit through one `closeModal()` helper (cancel, backdrop, Escape, success, error).
- On the confirm handler, a missing selection must **close**, not `return` — a bare `if (!id) return`
  leaves the dialog stuck open when the state is empty.
- Close in the `catch` as well, or a failed request leaves the dialog up.

### Copying a WAL-mode SQLite file with `cp` produces an empty backup

A `node:sqlite` database runs in **WAL mode**, so `poskedai.db` can sit at 4 KB while the real data
lives in `poskedai.db-wal` (megabytes). `cp data/app.db backups/app.db` copies only the header —
the backup opens fine but every query fails with `no such table`. Always verify a backup by
querying it, never by checking that the file exists:

```python
src = sqlite3.connect('data/app.db')
src.execute("VACUUM INTO ?", (f'backups/app-full-{stamp}.db',))   # consolidates the WAL
src.close()
assert sqlite3.connect(backup).execute('SELECT COUNT(*) FROM rows').fetchone()[0] == expected
```

`VACUUM INTO` is the safe online copy (no need to stop the service). For an irreversible action
(a purge, a migration) take the backup **first** and prove it contains the rows — a backup that
only looks like one is worse than none, because it invites the delete.

### A bulk-delete route must be declared before the ':id' route

Express matches in registration order, so `DELETE /api/admin/registrations/:id` declared first
swallows `DELETE /api/admin/registrations/all` — the bulk request parses as `id = "all"`, fails
`Number.isFinite`, and returns **400** with a puzzling "ID tidak valid". Declare the literal path
above the parameterised one and leave a comment saying why the order matters.

For a destructive bulk action, make the UI state the true scope: read the **unfiltered** total
(from a summary endpoint) for the confirm text, not the filtered `pagination.total`. If a filter
is active, say so in the dialog — otherwise the user sees "3 rows" and has no idea the button is
about to delete 300. The endpoint itself ignores filters, so the dialog must admit that.

Return the affected count (`info.changes`) and surface it in a toast, so the result is
self-evident rather than something the user has to go and verify.

### SQLite ORDER BY and JS localeCompare disagree on digit runs

Sorting text that ends in digits produces **different orders**: SQLite's `NOCASE` collation
compares code points (`dumy1, dumy10, dumy11, dumy2`), while JavaScript's `localeCompare` uses ICU
rules and compares digit runs numerically (`dumy1, dumy2, dumy10`). A test that asserts
`API order === [...items].sort((a,b) => a.localeCompare(b))` therefore passes or fails *by
accident*, depending on the data:

- with `alias.*` / `e2e.*` / `izal.*` emails both agree — the bug hides;
- the moment digit-suffixed rows exist (imported dummies, generated keys), it breaks.

Assert against the **server's** contract, not the browser's: use `[...items].sort()` (default
UTF-16 code-unit order) to match SQLite `ORDER BY col ASC`. If the UI genuinely needs natural
sorting, change the SQL (`ORDER BY CAST(...)` on a numeric suffix) rather than the test.

Same trap for pagination: a page-1 assertion can't see index-1 divergence, so compare the full
list (`per_page=100`) when testing an ORDER BY.

### Seeding "social proof" rows for a public counter

A landing page often shows a signup count, so a fresh site looks dead. Seed it deliberately and
keep it recoverable:

- Tag the rows in a dedicated column (`source='dumy'`) so they are auditable and removable with
  one statement (`DELETE FROM registrations WHERE source='dumy'`) — never leave fake rows
  indistinguishable from real signups.
- Spread `created_at` over the past weeks instead of loading them all on one timestamp; a single
day with 54 signups reads as fabricated, and the dashboard's "today" / "7 days" / "top city"
  cards stay plausible instead of spiking.
- Only the NOT NULL columns need filling; leave optional ones null so the dashboard renders its
  normal dashes rather than inventing data you don't have.
- Insert with a seeded RNG for a deterministic rerun, in one transaction, and print the row count
  back for verification.

### `email-only` export: prove the narrow projection, don't assert it

When asked for "just the emails", a separate export that drops the other columns, verify by
**reading the generated files back**, not by trusting the `SELECT`: reopen the workbook and count
non-empty columns (must be exactly the No+email pair), check every cell against
`/@gmail\.com$/`, and confirm the total cell count equals `2 x rows`. A leaked column is invisible
in the HTTP 200 and in the sheet name. Give the group its own path prefix (`/api/admin/email/*`)
rather than suffixes on the existing one, and keep the full-data buttons labelled distinctly
("Data Lengkap") so the two families can't be confused.

### Ad-copy: lead with the outcome, and cut the internal vocabulary

A landing page used for paid ads is not a feature list. Users arrive from an ad and decide in
seconds, so every section must answer "what do I get?" rather than "what does it do?".

- **Read the actual product source before writing.** Clone the app repo and find what is
  **gated** (grep for `isPro`, a paywall dialog, feature flags). The gated set *is* the offer:
  if unlimited staff, report export, and a global catalog sit behind Pro, then "Pro free for
  N months" is a genuinely strong hook — an empty one if you invent benefits instead.
- **Rewrite features as benefits.** `"Login pengguna toko / kasir"` → deleted (nobody buys a
  login); `"Registrasi toko baru"` → deleted; `"Verifikasi akun via OTP e-mail + kirim ulang"`
  → deleted; `"Perbandingan kredensial memakai timingSafeEqual"` → never published at all.
- **Ban the internal vocabulary** and assert on it in the browser rather than eyeballing:
  `js("['OTP','Room/SQLite','WorkManager','WebSocket','role'].filter(t => document.body.innerText.includes(t))")`
  must come back empty. Terms the *developer* recognises are noise to a shop owner.
- **Prefer concrete numbers over adjectives**, and keep them consistent with on-screen art: if
  the hero screenshot shows `Rp 80.300`, a floating card claiming `Rp 412.500` contradicts the
  image the visitor can see. Extract the figures from the asset (`tesseract shot.webp - -l ind+eng`)
  and reuse those exact values.
- **Cut fields the ad doesn't need.** Every extra input costs completions; "device" and "notes"
  are qualifying questions for a sales call, not for a pre-registration form. Remove the markup
  **and** the JS that reads it — a payload builder touching `form.device.value` throws once the
  field is gone.

### Direct-patch tools can mangle multi-byte characters — verify, don't assume

A `patch`/find-replace tool that round-trips UTF-8 through a non-UTF-8 layer can silently turn
emoji into U+FFFD (`�`) — the edit reports success and the file still lints. The diff itself
may *display* replacement characters for perfectly good input, so a visual glance proves nothing
either way.

Always count, at the byte level, before and after touching non-ASCII content:

```bash
python3 -c "d=open('public/index.html','rb').read(); print('U+FFFD:', d.count(b'\xef\xbf\xbd'))"
```

When it is genuinely corrupted, repair it with explicit codepoints through a real interpreter
instead of the patch tool, matching on a stable nearby anchor (the label text) rather than the
emoji itself:

```python
pat = re.compile(r'(<span class="b-ico">).*?(</span><div><strong>' + re.escape(label) + r')')
t = pat.sub(lambda m: m.group(1) + '\U0001F465' + m.group(2), t)
```

Note a diff can *show* mojibake without the file being damaged — confirm from bytes before
rewriting working content.

### Test fixtures that write to the live database must clean up after themselves

A public "sudah mendaftar" counter reads `COUNT(*)`. Any test that registers a row through the
real POST endpoint therefore moves a **number visitors can see** — and a suite that only deletes
its *main* fixture leaves one row behind per run, so the counter climbs every time the tests run.
It looks like organic growth, which is exactly why nobody notices.

- Delete **every** row a test creates, not just the primary one. A secondary fixture (the row
  proving `googlemail.com` is accepted) is the one that gets forgotten.
- Keep the created id and clean up unconditionally, after the assertions:
  ```js
  let aliasId = null;
  /* ...register... */ aliasId = body?.data?.id ?? null;
  /* later, in the teardown section */ if (aliasId) await req(`/api/admin/registrations/${aliasId}`, { method: 'DELETE' });
  ```
- Prove it by running the suite twice and asserting the total is unchanged: `total` after a
  regression run must equal `total` before it.
- Prefer a non-destructive assertion where possible (a duplicate check, or a payload the server
  rejects) so the fixture never becomes durable data.

## Pitfalls

- **A stale browser cache fakes a broken deploy.** `getComputedStyle` reporting old values while
  `curl` shows the new file means the browser, not the server. Confirm against the origin
  (`curl http://127.0.0.1:PORT/assets/x.css`) *and* the CDN URL, then re-test with
  `cdp('Network.setCacheDisabled', cacheDisabled=True)`.
- **A test suite with default credentials fails after you rotate the admin password.** It looks
  like a regression in every downstream assertion (login fails, so session, list, search, sort
  all fail). Source the real values from `.env` (`set -a; . ./.env; set +a`) before concluding
  anything broke.

- **`Cannot use import statement outside a module`** — set `"type": "module"` in package.json.
- **`node:sqlite` prints an experimental warning** — expected, harmless.
- **Search silently ignores a column** — if you filter in JS, a forgotten field just returns
  fewer hits. Build the SQL `LIKE` list deliberately and test a query per searchable column.
- **Scroll-reveal animations can hide content** if `IntersectionObserver` misfires: add a
  `window.load` fallback that adds the visible class to anything still un-revealed, and respect
  `prefers-reduced-motion`.
- **A `null` DB column reaching `toLocaleString`/`String()`** renders "null" in the UI —
  coalesce to `'-'` in the row mapper.
- **Copying the db file while WAL is active** is safe-ish, but prefer stopping the process
  or `sqlite3 db ".backup out.db"`.

## Production notes

Run behind Nginx/Caddy with HTTPS (the `secure` cookie flips automatically via
`X-Forwarded-Proto`), and manage the process with pm2 or a systemd unit
(`Restart=always`, `Environment=NODE_ENV=production`).
