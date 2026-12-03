# GHP Health / Helixaris — Dual-Brand E-Commerce Platform

## Original problem statement
Build an e-commerce website cloning ghpresearch.co.uk. Scrape product data, implement a full backend, create an admin dashboard, and integrate payments. Multi-page UI, custom branding, admin product/order management, custom "Peptide Tools" section, Certificates of Analysis (COAs) public gallery, an Ambassador tracking system, a full-fledged Coaching platform, and a **Dual-Brand Mirror Architecture** (GHP Health and Helixaris Bioscience) running off the same codebase via GitHub repo mirroring.

## Architecture snapshot
- **Frontend**: React + Tailwind + shadcn/ui, theme controlled by `REACT_APP_BRAND`.
- **Backend**: FastAPI + Motor (async MongoDB), Emergent Object Storage for images/COAs.
- **Payments**: Wallid (open-banking) live; Square Payment Links present but **currently greyed out** on checkout pending Xoalia merchant approval.
- **Emails**: Resend API — Ambassador welcome + Order confirmation + Coaching flows.
- **AI**: Emergent LLM Key drives Gemini Nano Banana (product/COA imagery) and Claude Sonnet (research-profile text).
- **SEO**: react-helmet-async per-page tags, JSON-LD Product schema, dynamic sitemap.xml, tuned robots.txt.

## Deploy story
- Primary repo: `pep-hub` (GHP Health).
- Mirror repo: `pep-hub-helixaris` — synced via `/app/scripts/mirror-to-helixaris.sh` on every push.

## Test credentials
See `/app/memory/test_credentials.md`.

---

## What's live now (chronological)

- ✅ **Product catalogue export** (Nov 2026, self-tested): `GET /api/products/export?format=csv|json` (admin) — 36 columns: id/slug/name/category/price/was_price/options/stock/visible/featured/badge/descriptions/absolute image URLs/product URL/all research-profile fields/timestamps. "Export CSV" button on Admin → Products. `backend/export_products.py` also runnable as a script.
- ✅ **Phone + WhatsApp nudges** (Nov 2026, self-tested): request `phone` now copied to `coaching_clients.customer_phone` (50 existing clients backfilled from their request); `PATCH /coaching/coach/clients/{id}/contact` and `PATCH /coaching/my/contact` normalise to E.164 (07… → +447…); `my/membership` returns `customer_phone`. UI: `components/coaching/WhatsAppNudge.jsx` — `wa.me` links with pre-written texts (unread message / check-in nudge / enquiry reply); shown on coach client header (editable number), Clients cards, Requests cards; members add/edit their mobile on Portal → Messages.
- ✅ **Certificate redesign** (Nov 2026, self-rendered + live-issued check): `backend/certificate_render.py` (moved out of routes) — landscape A4 with brand panel (logo feathered onto panel colour sampled from the logo, "COACHING PROGRAMME", coach signature block, issue date, certificate no.), white content column with eyebrow, serif headline, underlined name, "COMPLETED 2026" seal, stat tiles with accent top-bar, before/after photo frames, "THE JOURNEY" summary, large accent quote mark + attributed quote, coach note, disclaimer footer. Two-pass layout spreads spare height. Share PNG also brand-logo'd with cropped rounded photos and adaptive quote. Logos in `backend/assets/`.
- ✅ **Photo upload hardening** (Nov 2026, self-tested): `_normalise_photo` in coaching_owner_routes — HEIC/HEIF → JPEG via pillow-heif, EXIF rotation fixed, images >2000px or >3MB resized to 2000px JPEG q88. Storage = Emergent managed object storage (already live for product images).
- ✅ **Client feedback loop + certificate journey summary** (Nov 2026, testing agent iteration_30 — all pass after fixes): `routes/coaching_feedback_routes.py` — member `/my/feedback` (GET/POST), coach `/coach/clients/{id}/feedback`, `/feedback-request` (POST/DELETE), `/coach/feedback`, admin `/admin/feedback` (summary: NPS, avgs, goals), public `/testimonials` (allow_public only, first name). Form: 4 star ratings, NPS 0–10, goal yes/partly/no, went well / improve, testimonial + certificate/public permission ticks. End-of-plan request blocks certificate (409) until answered unless `skip_feedback_check`. Certificate options: `stats` picker (weeks/weight/checkins/doses), `include_summary`+`summary_text`, `feedback_id` to print the client's own approved quote (attributed). Emails: request to client, received notice to owner+coach. UI: portal Feedback nav/page + dashboard prompt, coach FeedbackPanel + dashboard summary, admin KPIs feedback section, public testimonials on /coaching (also on the logged-out gate). Sonner `<Toaster/>` mounted in App.js (was missing globally).
- ✅ **7-day dose calendar grid** (Nov 2026, self-tested): `components/coaching/WeekCalendar.jsx` — Mon–Sun columns, Prev/Today/Next week nav, today column gold, entries are tickable chips that turn solid green when done; "x/y ticked off this week". `MyCoaching` accepts `onToggle` so `PortalPlan` updates its own proto → Overview "Doses ticked off" % and Today statuses update live.
- ✅ **My Plan visual restyle to mockup** (Nov 2026, self-tested desktop+mobile): heading "My plan & weekly check-in"; tabs are gold-gradient pill buttons with icons (active highlighted); Overview = 2-col — left "Your personalised plan" card (Coach reviewed badge, progress bars, Supplement plan table Item/Timing/Status with Done/Due today, Peptide plan info rows + gold "View plan", Resources strip), right embedded Weekly check-in form (`PortalCheckin formOnly`); bottom coach bar with avatar initial + "Send a message".
- ✅ **Tabbed My Plan** (Nov 2026, self-tested): `/portal/plan` tabs Overview (progress bars, today, coach notes, next review) / Supplements (coach `supplement_plan` + supplement items with add-to-cart) / Peptide plan (peptide items + full calendar incl. supplements, tickable) / Check-in (embedded `PortalCheckin`). Protocol items have `kind` ('peptide'|'supplement'), set via toggle in coach add-item form; calendar entries carry `kind`. `MyCoaching` accepts `sections` + `itemKind` props.
- ✅ **Wall of Wins** (Nov 2026, self-tested): members opt in per certificate (`PATCH /coaching/my/certificates/{id}/share`, coach can moderate via `/coach/certificates/{id}/share`); `/portal/wall` (`GET /coaching/wall`, images via `/coaching/wall/{id}/image`) visible to active members, coaches, admin only.
- ✅ **Share image, photo compare, certificate email** (Nov 2026, iteration_29): certificate issue also renders a 1080×1080 PNG (Pillow, Liberation fonts) → `GET /coaching/certificates/{id}/image`; `PhotoCompare` first-vs-latest on Progress; `send_email` option emails PDF attachment + coach note via Resend (`send_certificate_email`), `emailed_at`/`email_error` on the cert doc.
- ✅ **Owner KPIs, progress photos, completion certificates** (Nov 2026, iteration_28): `/admin/coaching-kpis` (`GET /coaching/admin/kpis`: revenue, members, plans by tier, conversion, 6-month bars, engagement, earnings table); membership orders now count in coach earnings/payouts. Private photos (`coaching_photos`, object storage, served via auth-checked `GET /coaching/photos/{id}` — member + their coach only, admin 404) uploaded from `/portal/progress`. Certificates (`coaching_certificates`, reportlab landscape A4 PDF in object storage): coach picks options on client page (`CertificatePanel`), member opens from dashboard `certificate-card`. File: `backend/routes/coaching_owner_routes.py`.
- ✅ **Coach broadcasts + Sunday nudges** (Nov 2026, iteration_27): `coaching_broadcasts` (coach POST/GET/DELETE `/coaching/coach/broadcasts`, member `GET /my/broadcasts`), shown atop portal dashboard (pinned first) and in coach view. Cron `checkin-nudges` Sunday 10am UK → `POST /api/coaching/cron/checkin-nudges` emails active members with checkin module and no check-in in 6 days; `last_nudge_at` prevents repeats.
- ✅ **Coach-side tools** (Nov 2026, iteration_26): `/coach` "Needs your attention" panel (`GET /coaching/coach/attention`: unreviewed check-ins, unanswered messages, expiring ≤5d, lapsed, unpaid first month); "View client's portal" (`/coach/clients/:id/portal/*` renders PortalLayout in coach mode via `GET /coach/clients/{id}/portal-view`; read-only except messages as coach); coach Resources page (`/coach/resources`, shared `ResourcesManager`); protocol `next_review_date` shown on client dashboard with coach notes.
- ✅ **3-tier coaching memberships + client portal** (Nov 2026, tested iteration_25): Bronze £49 / Silver £89 / Gold £149 per month, editable in Admin → Coaching Plans (`coaching_plans` collection, modules per tier). Customer picks a tier on `/coaching` (request carries `tier`) or sends a general question. Coach accepts → Membership panel on client page → "Email first month pay link" (order purpose `coaching_membership`, source paylink). Paid order → `paid_until` +30 days (lazy sync in `membership_state`). `/portal` (PortalLayout + Dashboard/Plan/Check-in/Progress/Messages/Resources) only renders while active; modules gated per tier with upgrade prompts. Weekly check-ins (`coaching_checkins`, weight syncs to weigh-ins) reviewed by coach. Resources library (Gold) managed in admin. Daily cron `.emergent/crons.yml` → `POST /api/coaching/cron/renewals` (Bearer WEBHOOK_CRON_SECRET) creates renewal pay links 3 days before expiry + lapsed email. Account page shows MembershipCard. Protocol has `supplement_plan` (Silver+).
- ✅ **Acquirer compliance policy pages** (for Xoala technical form): `/privacy-policy`, `/shipping-policy`, `/refund-policy` (shared `components/PolicyPage.jsx`), footer links, sitemap entries, Terms no longer says "all sales are final", checkout compliance checkbox now accepts Terms + Refund + Shipping + Privacy, billing-descriptor note under card button. Tested iteration_24.
### November 2026
- ✅ **Pause all payments switch**: `Settings.payments_paused` + `payments_paused_message` (Admin → Settings → "Pause all payments"). Checkout + PayLinkPage show an amber banner and grey out / disable every payment option (`opacity-40 grayscale pointer-events-none`); Wallid and Xoala `create-payment` return 503 while paused. Orders can still be placed (saved unpaid). Context: Revolut closed the account; Wallid payouts reverted.
- ✅ **Apology invoices sent (live)** 4 Nov: GHP-2293, 2288, 2283, 2280, 2278, 2274 via `POST /api/orders/admin/resend-invoices {order_ids, note}` (new optional `note` → highlighted box + "Our apologies —" subject). GHP-2286 deliberately skipped (exact duplicate of 2288, same customer/basket). Live `/api/xoala/config` confirmed `configured:false` after republish.
- 🚨 **Fixed: sandbox Xoala exposed on live** — the secret key had been saved to the live slot too, so www.ghp-health.com showed "Pay by Card" and sent 7 customers to the Xoala sandbox (EUR demo page; no money moved, orders GHP-2274/2278/2283/2286/2288/2293 left unpaid, GHP-2280 declined). Guard added: `_enabled_for(request)` — when `XOALA_BASE_URL` contains "sandbox", card payments are only enabled if the **Host** header (not X-Forwarded-Host — spoofable) contains `preview.emergentagent.com` or localhost. `/config` → configured:false and `/create-payment` → 503 elsewhere. Verified by testing_agent (iteration_23). User must republish for it to take effect on live.
- ✅ **Full order history**: `GET /api/orders/all?limit&skip&q` (newest first, limit capped 1000, `q` regex over order #, email, first/last name, "first last", payment ids) + `GET /api/orders/count`. Admin Orders loads 500, "Load older orders (N more)" appends pages; search box (≥2 chars, debounced) searches the entire DB server-side; count label "Showing X of Y". Previously hard-capped at 1000 most recent.

### October 2026
- ✅ **Refund confirmation email**: `email_service.send_refund_email(order, amount, refunded_total, full, card)` fired (fire-and-forget) from the Xoala refund endpoint after a successful refund — subject "Refund issued · £X · order N" (or "Partial refund…"), shows amount, card last-4 (from `xoala_card`), 3–5 working day note. Verified via Resend (both variants).
- ⚠️ **Xoala card refunds (built, NOT yet verified)**: `POST /api/xoala/admin/{order_id}/refund {amount?}` → REST authToken (`authentication.partnerId`, `merchant.username`=`XOALA_MERCHANT_USERNAME`, `authentication.sKey`) then `POST /transactionServices/REST/v1/payments/{paymentId}` with `paymentType=RF`, checksum `memberId|secret|paymentId|amount`, headers `AuthToken` + `Authorization: Bearer`. Partial refunds tracked in `xoala_refunds`/`xoala_refunded_total`; full → `payment_status=refunded`. Admin order page: "Refund card payment" button (prompt for amount). **Blocked**: sandbox authToken rejects every login name tried ("Invalid login name… [A-Za-z0-9]") — need Xoala to supply the alphanumeric REST API username for the demo merchant (and confirm the AuthToken header name). Xoala fields added to `OrderOut`. `merchantTransactionId` now `{order}-{attempt}-{6hex}` (Xoala requires global uniqueness; counter resets in preview collided).
- ✅ **Xoala card payments (sandbox-verified)**: `backend/routes/xoala_routes.py` — hosted "Standard Checkout". `POST /api/xoala/create-payment` returns signed form (MD5 `memberId|totype|amount|txn|redirectUrl|secret`), frontend auto-POSTs to `{XOALA_BASE_URL}/transaction/Checkout`. Xoala POSTs result to `/api/xoala/return` (verify `paymentId|txn|amount|status|secret`, amount match → `mark_order_paid` → 303 to `/order-confirmation/{n}?xoala=1` or `/checkout?xoala=failed`), JSON to `/api/xoala/notify` (idempotent). txn id = `{order_number}-{attempt}`. Callback host derived from request Origin (works per-domain). Env: `XOALA_BASE_URL`, `XOALA_MEMBER_ID` (14850), `XOALA_TOTYPE` (Xoala), `XOALA_PARTNER_ID` (478), `XOALA_TERMINAL_ID` (sandbox 9962 = EUR/VISA), `XOALA_CURRENCY` (sandbox EUR — **sandbox has no GBP terminal**), `XOALA_SECRET_KEY` (secret card). Button hidden when not configured. Checkout shows "Pay by Card" (TEST MODE note in sandbox). Tests: `tests/test_xoala.py` (7). Full sandbox flow verified: card 4761340000000035 → Tribe 3DS simulator → paid + emails. **Go-live**: live host + GBP terminal id + live secret (live slot) + `XOALA_CURRENCY=GBP`; then add Xoala to footer payment badges and admin provider badge copy.
- ✅ **Calculator**: Eloralintide 10mg pen added to Pen Protocol tab (`PenProtocol.jsx` COMPOUNDS: 10 mg / 2 ml → 0.05 mg per click, 20 clicks/mg, weekly). The vial preset card was removed again at user request.
- ✅ **Eloralintide pen image**: `frontend/public/pens/eloralintide-10mg-pen.png` (user to set path on the live product).
- ✅ **Pack images regenerated from the real vial photo** (image-edit of `eloralintide-10mg.png` → true likeness; 848×1264). **Research profiles for all 12 bundled** in `backend/data/product_pack_oct2026_profiles.json` (generated via `backend/generate_pack_profiles.py`, canonical 2–8 °C storage); the seed attaches them on create, and `need_profile` lets the button attach profiles to already-imported pack products. **"Just landed" strip** (`components/JustLanded.jsx`) on Home: horizontally scrollable row of visible products created in the last 14 days, auto-hides after.
- ✅ **October 2026 vial pack (12 products)**: images in `frontend/public/vials/*.png` (GHP-branded, generated via `backend/generate_product_pack_oct2026.py`), data in `PACK_OCT_2026` in `routes/admin_seed_routes.py`. `GET/POST /api/admin/seed/product-pack-oct-2026` (idempotent; skips existing slugs). Admin → Products shows "Add new vials (N)" while any are missing. Prices are researched suggestions (see chat/table) — user to adjust. ACE-031 10mg priced at £165 (market only lists 1mg at £25–47).
- ✅ **Resend invoice emails (Orders)**: `email_service.send_invoice_email` — unpaid + bank details configured → subject/heading "New payment option: pay by bank transfer" with a bank-details block (account, sort code, number, reference = order number, amount) + PDF (with bank details); paid → plain "Your invoice" copy. Endpoints: `POST /api/orders/admin/{id}/resend-invoice`, `POST /api/orders/admin/resend-invoices {order_ids}` (bulk, per-order sent/failed). Stamps `invoice_resent_at` / `invoice_resend_count` on the order (exposed in OrderOut). UI: per-row Send icon, "Email invoices to unpaid (N)" header button (uses the currently filtered list, confirm first), "Email invoice" button on order detail.
- ✅ **Bank-transfer feature merged into the GHP job** (from fork commit `0834d96` via the Pep-hub-helixaris mirror; merge `28f9ac5`). Fork lesson: NEVER publish a forked GHP chat as a Replace — it switched the live site to the fork's DB (restored by support). Update Helixaris only from inside the Helixaris chat; bring fork code over via GitHub + `git merge`, then Republish from the GHP chat.
- ✅ **Organisation visibility in Traffic**: `backend/ip_org.py` resolves visitor IP → ASN/network owner via Team Cymru DNS (keyless) + reverse DNS, cached 30 days in `ip_orgs` (TTL index). Classifies `public` (gov/NHS/edu/BBC…), `org` (companies), `consumer` (O2/EE/BT/Sky…), `hosting` (AWS/Cloudflare…), `unknown`. Page views enriched async (`org`, `asn`, `org_kind`). Traffic page shows "Organisations viewing the site" panel (public + org only, consumer/hosting hidden) with visitors, views, pages, last seen; public-sector flagged.
- ✅ **Built-in Traffic analytics (Admin → Traffic)**: cookie-free first-party tracker (`components/PageViewTracker.jsx` → `POST /api/analytics/pv`). Server hashes salted daily IP+UA for unique visitors (no cookies/consent needed), drops bots and admin/portal paths, classifies referrers (Google, Instagram, TikTok…) and device by viewport. `GET /api/admin/analytics/summary?days=7|30|90` returns daily series, totals vs previous period, top pages, sources, devices. Page: `pages/admin/AdminTraffic.jsx` (recharts area chart). Collection: `page_views` (indexed on `ts`, `date+visitor`). Env (optional): `ANALYTICS_SALT` (falls back to JWT_SECRET).
- ✅ **Bac Water basket upsell**: `components/BacWaterUpsell.jsx` in Cart — shows when any `vials` item is in the basket without `bac-water`; one-click add at live price, "No thanks" dismisses for the session.
- ✅ **Blocked-attempt email alerts**: `email_service.send_blocked_attempt_email` fired from `blocklist.record_hit` (fire-and-forget) to `ADMIN_NOTIFY_EMAIL` with the details the customer used, channel (checkout / pay link), attempt count and the matched block.
- ⚠️ Known pre-existing: Cart page rows overflow horizontally at 390px (price column clipped) — not yet fixed.
- ✅ **Customer Blocklist (Orders tab → "Blocked customers")**: admin bans by name / email / address line 1 + postcode. Enforced server-side on `POST /api/orders` and paylink `PUT /api/orders/pay/{id}/address` (403, friendly message; checks shipping *and* billing). Matching is case/space/punctuation-insensitive: email, OR postcode+address1, OR postcode+full name, OR name-only entries. Entries record `hits` + `last_hit_at`. Per-row "ban" icon + "Block customer" on order detail (`/api/admin/blocklist/from-order/{id}`); orders list shows a BLOCKED badge via `/api/admin/blocklist/matching-orders`. Files: `backend/blocklist.py`, `backend/routes/blocklist_routes.py`, `frontend/src/pages/admin/CustomerBlocklist.jsx`. Tests: `backend/tests/test_blocklist.py`, `test_reports/iteration_20.json`.

### September 2026
- ✅ **Canonical Storage & Handling text**: Storage line is now deterministic across all Research Profiles (fixes Cagrilintide "-20 to -80 °C" drift). Backend forces canonical text in AI generator, plus new admin "Fix storage text" button + endpoint to backfill existing profiles.
- ✅ Helixaris oral peptides category DB fix
- ✅ Local uploads → Object Storage with lazy DB hydration
- ✅ Dual-repo mirror script
- ✅ Peptide Calculator mg/mcg toggle + SVG syringe
- ✅ Underwriter Compliance Pack — age-gate + checkout tickbox + footer legal
- ✅ WhatsApp community CTA in invoices & confirmation
- ✅ Square Payment Links (Hosted Checkout) — Apple/Google Pay, HMAC webhook, safety-net poller
- ✅ Admin "Sync from Square" bulk + per-order
- ✅ Ambassador welcome email auto-send + resend button
- ✅ Square Pay-by-Card button **greyed out** on checkout (Xoalia stopgap)
- ✅ Admin download PDF invoice per order + row icon in list
- ✅ MT-2 product renamed (from Tropical Tan) — new pen image in MOTSc premium style
- ✅ ARA-290 10mg new product, £23, branded vial image generated
- ✅ Marketing subtitles (`tagline`) hidden from all public product cards + detail pages
- ✅ Compliance-oriented Research-Use Policy page live at `/research-use-policy` + footer link
- ✅ **COA clean-up pipeline** — Ruby watermarks removed, supplier client/email replaced with GHP Health across 15 COAs
- ✅ **SEO Wave 1**
  - react-helmet-async per-page SEO component (title, meta, canonical, OG, Twitter)
  - JSON-LD Product schema on every product page (price, availability, brand, offer)
  - Dynamic `/api/sitemap.xml` (82 URLs) referenced from `robots.txt`
  - Middleware allow-list for indexable paths (sitemap + uploads keep `noai` only)
- ✅ **SEO Wave 2**
  - `ResearchProfile` schema on Product model — overview, molecular data, sequence, mechanism, study systems, areas of research, key finding, limitations, open questions, storage, references, PubMed query
  - Claude Sonnet 4.5 admin AI-generate endpoint per product
  - Fire-and-forget bulk backfill background job with status polling
  - Admin editor UI (collapsible section on Product form with "AI-generate" button)
  - Peptiology-style public display block on ProductDetail — chips, spec table, collapsibles, PubMed + ClinicalTrials.gov deep links

---

## Backlog (prioritised)

### 🔴 P0 — blocked on external
- **Xoalia merchant swap-in** — waiting on banking approval. Once cleared, wire Xoalia into checkout + remove Square greyed-out button.
- **Helixaris legal copy** — awaiting Helixaris Ltd registration to publish real T&Cs / Privacy / address.

### 🟡 P1 — SEO Wave 3 (in-flight)
- **#4 Customer reviews** — verified-buyer only; JSON-LD `AggregateRating` emission (skeleton in SEO.jsx already).
- **#5 "Add Bacteriostatic Water" cart upsell**.
- **#6 Bundle pricing** — 2 for X%, 3 for Y%, 5 for Z%.
- **#9 Blog engine** — admin-editable posts, category taxonomy, related-product embed.
- **#10 Peptide Index / Library page** — Peptiology-style directory.

### ✅ 2026-10-23 — Manual bank transfer payment option (preview only, NOT yet live)
- Admin Settings → "Bank transfer" (account name / sort code / account number). Option hidden while account number is blank.
- Checkout: "Pay by bank transfer" button under Wallid (needs compliance tick) → shows details + reference = order number + amount, clears cart, customer can download the PDF invoice (GET /api/orders/{id}/invoice.pdf). POST /api/orders/{id}/bank-transfer sets payment_provider=bank_transfer.
- Unpaid PDF + admin printable invoice show the bank block; admin list shows an "Awaiting transfer" badge. Stock is NOT held until paid.
- Admin PATCH payment_status→paid now runs mark_order_paid (stock decrement once, promo usage, confirmation email + paid invoice, source=manual, status=processing). Tests: iteration_22 + backend/tests/test_bank_transfer.py (6/6).
- ⚠️ This chat is the FORK job 411a925d (preview dual-brand-store). NEVER publish it as Replace on GHP. Ship via GitHub → pull into the original GHP chat (ca026de8) → republish there.

### ✅ INCIDENT RESOLVED 2026-10-21 — Emergent support re-bound GHP live to `ghp-ecommerce-pay-test_database`. Verified read-only (iteration_21.json, 100%): orders up to GHP-1921, 66 products / 40 variants. User chose NOT to import stray GHP-054/055. History below kept for reference.
### 🚨 INCIDENT 2026-10-20 — GHP live bound to WRONG DB (history)
- Fork job 411a925d (this chat, preview dual-brand-store) published as "replace" on deployment eed29dfe (ghp-ecommerce-pay) → live now uses `dual-brand-store-test_database` (45 orders, GHP-055, £37.50 stale products). Real DB `ghp-ecommerce-pay-test_database` INTACT (1896 orders, latest GHP-1921, counters.seq 1921). RCAs in /app/deployer-agent-docs/.
- Rollback + republish from original job ca026de8 did NOT fix (system secrets regenerated from bad prod state). Only Emergent support can re-bind MONGO_URL+DB_NAME. Support disputes account ownership (user acct jongent84@gmail.com). Site set PRIVATE.
- After re-bind: verify live orders → GHP-1921; merge Clare Ballinger's GHP-054 (failed) & GHP-055 (pending) from dual-brand DB as GHP-1922/1923, bump counters.seq.
- Fallback (only if support can't help, user decides end of day): copy prices/variants from helixaris.com API, set counter to GHP-2000; orders/ambassadors/coaching data would be lost.
- NEVER publish a forked chat as Replace on GHP again; update Helixaris only from its own chat.

### 🔵 PLANNING — White-label Hub (user said "planning only, don't build yet")
User choices: clients sell their OWN stock + ship own orders; Hub calculates monthly sales and invoices a % commission (clients use their own merchant accounts — never route through ours); goal = shared engine; 1–5 clients in year 1.
Platform constraint (support_agent, unverified): ONE custom domain per Emergent deployment → true single-deployment multi-domain needs a proxy (e.g. Cloudflare Worker) proof-of-concept first.
Phased plan:
- Phase 1: Move brand.js config into DB "Store Settings" (admin-editable logo/colours/legal/emails/payment keys); new store = fork + deploy + fill form, no code edits.
- Phase 2: Hub "Sales Reporting" API per store (signed key) → Hub pulls monthly net sales.
- Phase 3: Hub commission engine — % per client, monthly statement + PDF invoice emailed via Resend, paid/unpaid status.
- Phase 4: Client onboarding checklist in Hub + white-label SaaS agreement (client owns compliance).
- Phase 5 (optional): Cloudflare-proxy PoC to run all stores on one deployment; migrate only if PoC passes.

### 🟢 P2 — nice-to-have
- Low-stock dashboard alert (banner when any variant ≤ 1 unit).
- Blood-testing affiliate partner page.
- Coach invoice labelling — differentiate "£9.99 consult" vs "plan renewal".
- Digit-substitution SEO for scheduled peptides (**do after Xoalia clears** — risky under compliance).

---

## Key files reference

### Backend
- `/app/backend/models.py` — `ResearchProfile` + `ProductBase.research_profile`.
- `/app/backend/routes/research_profile_routes.py` — AI-generate endpoints + background bulk.
- `/app/backend/routes/seo_routes.py` — dynamic sitemap.xml.
- `/app/backend/server.py` — middleware allow-list + router mounts.
- `/app/backend/routes/order_routes.py` — admin PDF invoice download.
- `/app/backend/routes/square_routes.py` — Square hosted checkout, webhook, reconcile.
- `/app/backend/generate_mt2_pen_v2.py` — MOTSc-style pen image generator.
- `/app/backend/generate_ara290_vial.py` — vial image generator.

### Frontend
- `/app/frontend/src/components/SEO.jsx` — meta/OG/Twitter/JSON-LD helper.
- `/app/frontend/src/components/ResearchProfileBlock.jsx` — Peptiology-style public display.
- `/app/frontend/src/pages/admin/ResearchProfileEditor.jsx` — admin editor UI.
- `/app/frontend/src/pages/admin/AdminProducts.jsx` — bulk-generate button + progress panel.
- `/app/frontend/src/pages/admin/AdminProductForm.jsx` — per-product editor + AI-generate.
- `/app/frontend/src/pages/ResearchUsePolicy.jsx` — public compliance-facing page.
- `/app/frontend/src/pages/ProductDetail.jsx` — renders SEO + Research Profile block.
- `/app/frontend/src/pages/Checkout.jsx` — greyed-out Square button.
- `/app/frontend/public/robots.txt` — allow search + block AI training + sitemap ref.
- `/app/frontend/public/index.html` — meta/canonical removed (Helmet handles).

## Environment variables
- Frontend: `REACT_APP_BACKEND_URL`, `REACT_APP_BRAND`.
- Backend: `MONGO_URL`, `DB_NAME`, `EMERGENT_LLM_KEY`, `RESEND_API_KEY`, Square keys, Wallid keys, `SITE_BASE_URL` (defaults to `https://ghp-health.com`).


## 2026-11-23 — Niftipay hosted card checkout (sole online provider)
- New `backend/routes/niftipay_routes.py`: `GET /api/niftipay/config`, `POST /api/niftipay/create-payment` (503 while paused), `POST /api/niftipay/webhook` (HMAC v1 signature; unsigned events confirmed against Niftipay API), `GET /api/niftipay/status/{id}` (poll fallback), `POST /api/niftipay/admin/{id}/refund` (partial refunds accumulate).
- Checkout now shows only the Niftipay "Pay by Card" button + manual bank transfer; Wallid/Xoala buttons removed from checkout (routes kept for history/refunds). Order confirmation polls Niftipay status when `?niftipay=1`.
- Secrets set: NIFTIPAY_API_KEY, NIFTIPAY_INTEGRATION_ID. Pending: NIFTIPAY_WEBHOOK_SECRET.
- Blocker: Niftipay account not activated (contract pending) → live checkout cannot be verified yet. Production payments remain PAUSED; un-pause once a live test payment succeeds (user approved).
- Tested: testing agent iteration 31 (backend + frontend pass); security findings fixed (strict order lookup, verification for all state-changing events, non-object bodies → 400).
- 2026-11-25: Niftipay account ACTIVATED — create-payment returns live payUrl (Worldpay hosted page: Apple/Google Pay, Visa/MC/Amex). Webhook secret set & verified (unsigned → 500, signed → 200). Added admin bypass: admin-logged-in users can pay while payments_paused (data-testid=admin-test-mode-banner) for live verification. Production still PAUSED pending live £ test by user.
- 2026-11-25: Live prod order GHP-2689 paid via Niftipay webhook ✔. Fixed: Order model now includes niftipay_* / refunded_amount fields (were stripped → admin refund button hidden); payment_status Literal + admin dropdown gained 'partially_refunded'.
- 2026-11-25: Added '5 Amino-1MQ 50mg Pen' (£55, pens, /pens/5-amino-1mq-50mg-pen.png) via idempotent startup seed (seed.seed_amino_pen) — appears on prod automatically after republish.
- 2026-11-25: Refund button now shows for any Niftipay order with niftipay_status=paid and remaining balance (independent of manual payment_status label). Added GET /api/niftipay/admin/events (webhook receipt log). Prod GHP-2689 was marked paid by poll not webhook — verify webhook delivery on prod via events endpoint after republish.
- 2026-11-25: Orders tab: removed Sync from Square + bulk 'Email invoices to unpaid' buttons. Added per-order 'Card payments are back' announcement email (POST /api/orders/admin/{id}/card-live-email, send_card_live_email, card icon button per row, card_live_email_at marker). Test send OK.
- 2026-11-26: Banking check on prod: 5 paid this morning (all via poll, NO 'paid' webhooks received — only 'refunded' ones arrive; raise with Niftipay). 5 orders since 08:30 stuck pending: Niftipay API shows pspStatus authorizationRefused/authorizationFailed (issuer declines, e.g. Chase UK) — not integration faults. Added Niftipay background poller (180s, 48h) + POST /api/niftipay/admin/sync-pending + 'Sync from Niftipay' admin button; stores niftipay_psp_status/card_brand.
- 2026-11-26: Added products via startup seed (seed.NEW_PRODUCTS): MVD-1 (SANA) 100mg × 30 caps £85 (/orals/mvd-1-sana-100mg.png), Cartalax 20mg vial £40 (UK avg £37–45) (/vials/cartalax-20mg.png).
- 2026-11-26: Research profiles for MVD-1 (SANA) and Cartalax (backend/research_profiles_new.py, applied idempotently at startup via seed). Just Landed row is automatic (recent created_at) so both appear on prod after republish.
- 2026-11-26: Ambassador pay links: POST /api/ambassadors/paylink (code forced, admin-set discount applied, catalogue only), GET /api/ambassadors/paylinks; order_routes.build_paylink shared builder; CreatePaylinkModal 'ambassador' prop; /ambassador/paylinks page + nav. Public /pay page switched Wallid→Niftipay card. Tested iterations 32–33 pass. Ambassador test acct in test_credentials.md.
- 2026-11-26: Area blocklist: entries with kind='area' (country and/or postcode_prefix) in db.blocklist; blocklist.area_matches/blocked_message; checkout + paylink address refuse with 'we don't currently ship to this area' (403); no admin alert email for area hits; admin 'Block an area' form in CustomerBlocklist. Tested iteration 34 pass. Preview has Ireland + BT area blocks (prod has none until admin adds).
- 2026-11-26: Public GET /api/shipping-restrictions (from area blocks, prefix→area labels). ShippingNotice component ('UK mainland only — unable to deliver to …') on Cart, Checkout address form; Shipping Policy lists excluded areas; checkout country dropdown hides blocked countries. Self-tested via screenshot.
- 2026-11-26: Coaching pay links confirmed on Niftipay (shared /paylink page); portal 'Pay by Card' wording, membership email copy, BankTrustBadges now card-scheme badges (Visa/MC/Amex/Apple/Google Pay).
- 2026-11-26: WhatsApp share (components/WhatsAppShare.jsx) on pay-link success screen (admin+ambassador) and ambassador link rows; wa.me prefilled message with items/total/discount/link. Tested iteration 35.
- 2026-11-26: Helixaris-branded images for the 3 new products added to /brands/helixaris/products and mirrored (init_helixaris.py picks them up by slug).
- 2026-11-26: Self-service password reset in existing JWT auth: POST /api/auth/forgot-password + /reset-password (hashed single-use 60-min tokens, rate-limited), branded email, /forgot-password + /reset-password pages, 'Forgotten password?' link on login, formatApiErrorDetail helper. Admin fallback: existing /auth/admin/reset-user-password. Self-tested (API + UI).
- 2026-11-26: Self-serve coaching purchase: POST /api/coaching/my/membership-checkout {tier} (auto-assigns default coach: settings.default_coach_id or first coach; creates coaching_client self_serve; one pending order; coach alert email). PlanPicker component on portal locked screen + dashboard 'Renew, upgrade or change plan'. Tested iteration 36 pass.
- 2026-11-28: Public Coaching page: tiers visible to everyone (request form still behind sign-in); 'Buy now' panel after selecting a tier → logged-in: membership-checkout → /paylink; anonymous: /login?returnTo=/coaching?buy=tier auto-resumes purchase. PayLinkPage skips address step for purpose=coaching_membership (OrderOut now exposes purpose/tier). Self-tested via screenshots.
- 2026-12-03: Unpaid invoice reminder email → card 'Pay £X now' button to /pay/{id}; PDF 'HOW TO PAY' card line when no bank details; GET /api/orders/pay/{id} serves any order; admin tooltip updated. Tested iteration 37.
