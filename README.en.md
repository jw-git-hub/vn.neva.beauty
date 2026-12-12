<p align="center">
  <img src="docs/home.jpg" alt="Neva Beauty home page" width="100%">
</p>

<p align="center">
  <a href="README.md">🇷🇺 Русский</a> · <b>🇬🇧 English</b>
</p>

<p align="center">
  🌐 <a href="https://vn.neva.beauty"><b>vn.neva.beauty</b></a> — live
</p>

---

## A beauty center website that got 5.75× more messenger clicks

**Neva Beauty** is a beauty and hardware-cosmetology center in Da Nang, Vietnam:
laser hair removal, lifting and rejuvenation, body contouring and facial care.
Its clients are Russian-speaking people living in Vietnam; appointments only,
service in Russian and English.

The center used to run on a website builder: search engines barely found it, and
of the people who did land on it, almost none went on to write. This site was built
from scratch to fix both halves of that.

<table>
  <tr>
    <td align="center" width="25%">
      <img src="vn.neva.beauty/assets/img/cat-apparat-700.webp" alt="Ultrasonic cavitation device" width="100%"><br>
      <sub><b>Body contouring</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="vn.neva.beauty/assets/img/cat-lift-700.webp" alt="Doublo SMAS lifting device" width="100%"><br>
      <sub><b>Lifting &amp; rejuvenation</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="vn.neva.beauty/assets/img/cat-epil-700.webp" alt="Laser hair removal, 800 nm device" width="100%"><br>
      <sub><b>Laser procedures</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="vn.neva.beauty/assets/img/cat-care-700.webp" alt="Facial care treatment with a mask" width="100%"><br>
      <sub><b>Skincare &amp; cosmetology</b></sub>
    </td>
  </tr>
</table>

---

## 📈 What changed

Two periods of equal length: the old builder-based site and the new one.

**Messenger clicks — the headline:**

| Metric | Old site<br><sub>1 Apr — 7 May 2026</sub> | New site<br><sub>1 Aug — 6 Sep 2026</sub> |
|---|---|---|
| **Visits with a messenger click** | **8** | **46** |
| **Share of visits with a click** | **2.5 %** | **8.8 %** |
| Clicks through to WhatsApp and Telegram | 13 | 54 |

**5.75× more messenger clicks, and their share rose 3.5×.** The second number matters more
than the first: the site got three times better at turning a visitor into someone
who actually writes.

**Where the people came from:**

| Metric | Old site | New site |
|---|---|---|
| **Visits from search** | **30** | **256** |
| Search share of traffic | 9 % | 49 % |
| Total visits | 322 | 520 |
| Page views | 603 | 1,187 |
| Pages per visit | 1.87 | 2.28 |
| Time on site | 1:23 | 1:36 |

Search traffic grew 8.5× — search went from the smallest channel to the largest.

An honest caveat: paid ads ran during the new period and brought 86 visits
(16 % of traffic) — a third of what search delivered. Ads do not explain the growth:
even with them removed entirely, non-paid traffic still rose from 322 to 434.

Two metrics moved the wrong way. Bounce rate rose from 17 % to 25 % — previously
almost everyone arrived from social media already knowing the center, now half the
traffic is cold search. Click-throughs to social media fell from 8.4 % to 5.0 %: the
old site worked as a shop window people left to finish the conversation on Instagram,
whereas now they write directly.

<sub>Traffic and conversion figures come from the center's Yandex.Metrica: clicks are
counted by the "messenger click" auto-goal, which catches clicks on every WhatsApp and
Telegram link and was active across both periods. How many of those people went on to
book and to pay, Metrica does not know. Speed and accessibility — Lighthouse 12 against
the production domain.</sub>

---

## 🎯 What the site solves for the business

**Each service can be found in search on its own.** Five categories, twelve services,
each with its own page carrying a description, prices and answers to common
questions. A search for "SMAS lifting Da Nang" now lands on exactly that page —
not on a line item in a general service list.

**Writing in is possible from any page.** A booking block sits on every service
page with its own heading — someone reading about laser hair removal writes from
right there, without hunting for contacts. The phone number was dropped from the
contact bar entirely: this salon's clients message rather than call.

**Search engines understand this is a salon.** Every page carries structured markup
telling robots: this is a beauty center in Da Nang, here are its services, here are
prices in dong, here are answers to client questions. Google and Yandex build rich
result cards out of that. The site is also readable by AI assistants — a dedicated
machine-readable map is published for them.

**Fast on a phone.** Pages are built in advance and served ready-made, with no
database and no engine in between. The site opens almost instantly even on a phone
on a weak connection: by Google's measurement the score went from 75 to 98 out of 100.
Pages work with screen magnifiers and voice assistants, and search engines
parse them without a single complaint — 100 out of 100 on both. And the page does
not shift while loading: your finger does not miss the button.

**Prices cannot drift from the price list.** All prices live in one file. Before
every publish, automation checks every figure on the site against it — and if even
one has drifted, the site simply does not ship. A wrong price on a salon's website
means either lost money or an awkward conversation at the front desk.

**Two languages, one site.** The Russian version lives at the domain root, the English
one under `/en/`: the same pages and prices, but with their own URLs and markup (both versions are in
one `sitemap.xml`). A language switch sits in the header and in the menu, and the choice is remembered.
Automatic redirection by browser language was turned off on 20 Nov 2026: it sent
Russian-speaking visitors with English-language phones to the English version, a quarter
of all entries in a month. For search engines, paired pages are tied together with `hreflang`.

**Two salons, linked.** The brand has a second location on Koh Samui
([th.neva.beauty](https://th.neva.beauty)). Both sites are built the same way and
point to each other: someone who landed in the wrong country from search moves to
the right site instead of closing the tab.

---

## 💰 What it costs the owner

| | |
|---|---|
| **Hosting** | 0 — static pages are served for free |
| **Builder subscription** | none |
| **Price updates** | edit one line; the site rebuilds and verifies itself |
| **New service** | two lines in one file — the service itself and its place in a section; page, menu, breadcrumbs and markup appear on their own. The English version will not build without a translation of the new service — the build names what is missing |
| **Shelf life** | no database, plugins or engine that need updating; only the builder that applies your edits ages over time |

---

## 🧭 What's on the site

**5 categories · 12 services**, pages generated from the taxonomy automatically:

| Category | Services |
|---|---|
| **Body contouring** | LPG massage · endosphere therapy · ultrasonic cavitation |
| **Lifting & rejuvenation** | SMAS lifting · Morpheus 8 (RF) · M22 photorejuvenation |
| **Laser procedures** | laser hair removal · tattoo removal · permanent makeup removal · carbon laser peel |
| **Skincare & cosmetology** | aesthetic cosmetology and facial care |
| **Hair** | Tokio Inkarami hair repair |

**Each language version has 17 pages**: the home page, three category pages, 12 service pages and a booking
page (`/zapis/`, `/en/booking/`), which the "Book" links in the Google Maps listing and on Instagram
point to. The fourth and fifth categories, "Skincare & cosmetology" and "Hair", each consist of a single
service and have no page of their own: in the menu they lead straight to the service. On top of that, each
language version has a privacy policy and a 404 page. English URLs live under `/en/` and are written in
English: `/en/laser-hair-removal/` instead of `/lazernaya-epilyaciya/`.

---

<details>
<summary><b>🔧 How it works — technical documentation</b></summary>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Jinja2-templates-B41717?logo=jinja&logoColor=white" alt="Jinja2">
  <img src="https://img.shields.io/badge/SEO-JSON--LD%20/%20schema.org-FF9900" alt="JSON-LD">
  <img src="https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white" alt="GitHub Actions">
  <img src="https://img.shields.io/badge/Hosting-GitHub%20Pages-222?logo=github&logoColor=white" alt="GitHub Pages">
</p>

Technically this is **not a CMS or a page builder**, but a custom static site
generator written in Python: content lives in YAML/JSON, templates are Jinja2, and
the output is clean static HTML served for free from GitHub Pages on a custom domain.
All content, SEO markup and prices are assembled from single sources of truth, and
price accuracy is guarded by an automated test.

### 🛠 Tech stack

| Area | Tools |
|---|---|
| **Language / build** | Python 3.12, custom `build.py` generator |
| **Templates** | Jinja2 (inheritance, macros, partials) |
| **Data** | YAML (`site.yml`, `content.yml`) + JSON (`prices.json`) |
| **Languages** | Russian is the master data, English is an overlay in `generator/data/locales/en/`; a language is described by a `generator/data/locales/<code>.yml` file |
| **SEO / AI data** | JSON-LD (schema.org) `@graph`, `sitemap.xml`, `llms.txt` |
| **Styles** | Plain CSS, cascade layers, `rcssmin` minification into a single bundle |
| **Fonts** | Self-hosted Cormorant + Manrope (variable woff2, cyrillic/latin subsets) |
| **Graphics** | SVG icons, `WebP` with `JPG` fallback, decorative canvas background |
| **Tests** | unit tests (`unittest`, `generator/tests/`), `check_prices.py` — price parity, `check_headings.py` — heading hierarchy (BeautifulSoup4), `check_fonts.py` — font coverage, `check_images.py` — image integrity, `check_contacts.py` — contact links, `check_i18n.py` — site languages, `check_layout.py` — text overlapping the price in "Popular" and narrow screens 250–403 px on every page, closed and with the menu open, and the header at the menu breakpoint 1199/1200 px with room for a seventh item without a dropdown (Playwright + Chrome) |
| **Analytics** | Yandex.Metrica |
| **CI/CD** | GitHub Actions → GitHub Pages, custom domain via `CNAME`; IndexNow notification about changed pages after deploy |

### 🏗 Architecture

A single generator pass turns data into a finished site. Data, markup and prices are
separated and each has a single source of truth; the build is deterministic and
reproducible in CI.

```mermaid
flowchart LR
    subgraph SRC["Sources of truth"]
        A["site.yml<br/>business · contacts"]
        B["content.yml<br/>copy · FAQ · taxonomy"]
        C["prices.json<br/>price reference"]
        L["locales/en/<br/>translation · glossary"]
    end
    subgraph GEN["generator/"]
        D["build.py<br/>orchestrator"]
        E["schema.py<br/>JSON-LD graph"]
        F["Jinja2 templates"]
    end
    A --> D
    B --> D
    C --> D
    L --> D
    D --> E
    D --> F
    E --> G["Static HTML<br/>vn.neva.beauty/"]
    F --> G
    G --> H{{"check_prices · check_headings · check_fonts<br/>check_images · check_contacts · check_i18n · check_layout"}}
    H -->|OK| I["GitHub Actions"]
    I --> J["🌐 GitHub Pages<br/>vn.neva.beauty"]
    J --> K["IndexNow<br/>Bing · Yandex"]
```

### ✨ Key engineering decisions

- **🎯 A single source of truth for content.** The category taxonomy is declared once
  in `content.yml`; from it the generator builds navigation, breadcrumbs, category
  pages and "see also" cross-links — desync between sections is impossible by design.

- **💰 Guaranteed price accuracy.** `prices.json` is the only source of prices. After
  the build, `check_prices.py` parses the generated HTML and JSON-LD and compares them
  against the reference — not just the number, but the price-list section, the item
  description and the currency — failing on any mismatch. The step is wired into the
  deploy: a price discrepancy never reaches production. An unparseable price format
  fails the build rather than silently dropping digits — numbers are never invented.

- **♿ Page structure under an automated test.** `check_headings.py` runs in the same
  deploy step and verifies heading hierarchy: exactly one `h1`, no skipped levels.
  A skip (`h1 → h3`) is invisible on screen but breaks screen-reader heading
  navigation and validity — three pages lived with one unnoticed.

- **🔤 Font coverage and image integrity under automated tests.** Fonts are subset to
  the required glyph set, so a new character in the copy would silently render in a
  system font — `check_fonts.py` catches that before production. `check_images.py`
  verifies paths and responsive sets: the homepage hero once failed to load inside
  Instagram's in-app browser, and that kind of failure is only visible if you know
  where to look.

- **🔎 A connected structured-data graph.** `schema.py` assembles one valid JSON-LD
  `@graph` (`Organization` + `BeautySalon` + `WebSite`) to which pages append their
  own nodes: `Service`, `FAQPage`, `BreadcrumbList`, `ItemList`, `AggregateOffer`
  (price range) and `OfferCatalog` — every price-list item as an `Offer` with a
  numeric price, so the service→price link reads unambiguously for search engines and
  AI assistants. Procedure surcharges ("+350,000 đ") are excluded from the price
  range: otherwise it would understate a service down to the cost of an add-on.

- **⚡ Speed optimization.** All CSS layers are concatenated into one minified
  `bundle.min.css` (a single render-blocking request instead of six), fonts are
  self-hosted as subsets, and the LCP image is preloaded. Fonts are variable: one file
  per subset covers every weight — 4 requests and 94 KB instead of 10 requests and
  209 KB spent re-downloading the same bytes under different weight names. Fallback
  font metrics are aligned to the brand fonts (`size-adjust`, `ascent-override`), so
  the page does not jump on a slow connection when fonts swap in. Removing
  render-blocking lifted production Performance from 75 to 98. Measured against the
  live domain (Lighthouse 12, mobile and desktop): Accessibility 100, SEO 100,
  Performance 94–98, CLS 0. Best Practices sits at 78: third-party Yandex.Metrica
  cookies, the deliberate price of having analytics.

- **🌍 Translation is an overlay on the Russian master.** The Russian data
  (`content.yml`, `prices.json`, `site.yml`) is the only source of structure. The English
  `generator/data/locales/en/content.yml` repeats the master's paths and holds only the
  translatable fields — headings, copy, questions and answers. Identifiers, images,
  section composition and price-list keys come from the master, so the structure of the
  languages cannot drift apart: an extra or missing key is a build error, and all problems
  are reported together as one list. The price list is translated by the `prices.yml`
  dictionary (Russian string → translation): it holds no numbers, the build substitutes
  prices from `prices.json`, so a new price never touches the translation. The privacy
  policy is a separate `privacy.html`; interface strings and URL slugs live in
  `locales/en.yml`. The build core does not know languages by name: a new language is a
  new `locales/<code>.yml` file.

- **📖 Glossary and a pair-of-strings autotest.** `glossary.yml` holds the approved terms
  ("Laser Hair Removal", not "laser epilation"). Required terms carry a `required` word
  that must appear in the English string whenever the Russian one contains the term, once
  for each such term. Every
  "Russian — English string" pair is checked mechanically (`translation_pairs.py`):
  numbers, `{…}` placeholders, links, tags and required terms. Deviations are allowed only
  in `pair_exceptions.yml`, each with a reason, and each lifts one check on one string; an
  exception that no longer lifts anything is itself a problem. What is still untranslated
  is shown by `python generator/translation_status.py en` — the same list the build fails
  on, grouped (copy, interface, site, price list, policy). For an approved translation
  there is a lock: `lock_translation.py` records fingerprints of the Russian strings, after
  which editing a Russian text without updating its translation fails the build (the lock
  for `en` is set: `generator/data/locales/en/content.lock.json`; after editing a Russian text, update its translation and re-lock with `python generator/lock_translation.py en`, in one commit).

- **🔀 Language switch and automatic selection.** Links to the same page in another
  language are built from a single route table (`routes.py`); labels come from the target
  language ("EN — English version") so a visitor recognizes their language without knowing
  the other. The automatic selection is a short script at the start of `<head>`: it acts
  on arrivals from outside, skips search and AI crawlers, link-preview fetchers and
  navigation within the site, reads a manual choice from `localStorage` (key `neva.lang`,
  written by `nav.js`), and otherwise matches the browser languages against the
  `browser_languages` groups in the language files; anyone matching no group gets English
  (`fallback_locale`). It is turned off with one line, `auto_language: false`, in
  `site.yml`, and has been off since 20 Nov 2026: it moved Russian-speaking visitors with
  English-language phones from Russian pages to English ones (115 of 439 entries in a month,
  while Google sent about 6 clicks to `/en/`). The script and its tests remain: `true` brings
  it back on rebuild. The root 404 sends unknown addresses under `/en/` to the English 404.

- **🌐 Language checks on deploy.** `check_i18n.py` reads the built pages and catches what
  opens and looks right: `canonical` and `hreflang` (all languages plus `x-default`, the
  English version) are compared with the route table, and `hreflang` on a page closed to
  indexing is an error; page structure (headings, FAQ questions, price-list rows, JSON-LD
  types) is identical in both languages; links, images and the manifest of the English
  pages point to existing files, and page links stay within the English version; there is
  no Cyrillic in English markup outside elements with a foreign `lang`; `sitemap.xml`
  contains the `canonical` of every built page with no duplicates and nothing extra; and
  there are no pages under `/en/` that the route table does not know. `check_prices.py` and
  `check_contacts.py` check prices and contact links in both languages.

- **📣 IndexNow after deploy.** The build places a key file `<key>.txt` in the site root
  (it contains the key itself); the 32-character key and the service address live in
  `generator/data/site.yml`, under `indexnow`. Also in the build, before publishing,
  `generator/indexnow.py` compares every `sitemap.xml` page of both languages with the
  live version, ignoring the `?v=` asset fingerprints (a CSS edit does not change the
  page text): a new or unreachable page counts as changed. After the site is published, a
  separate workflow job, `indexnow`, reports only the changed addresses to Bing and
  Yandex in a single request, and is skipped when nothing changed. A manual workflow run
  with the `indexnow_all` flag sends every `sitemap.xml` address — also the way to resend
  if the service refused. A failure neither turns the run red nor holds up the deploy —
  it stays a warning in the log: both the comparison step in the build and the sending job
  run with `continue-on-error: true`, and the job has `contents: read` permissions. The
  key can be rotated by replacing the value in `site.yml` — the build deletes the old key
  file.

- **✍️ Typography at render time.** `typography.py` applies per-language rules
  (`typography_rules.py`) to the finished HTML and inserts non-breaking spaces: short
  prepositions and conjunctions are not left at the end of a line, a number stays with its
  unit (`sessions`, `minutes`, `đ`, `%`), thousands groups do not break, a dash does not
  start a line. The rules differ for Russian and English. Only visible text inside
  `<body>` is touched; `<head>`, JSON-LD, scripts and attributes stay as they were, and the
  YAML texts stay clean, so translation pairs are compared without invisible characters.

- **🖼 English image names.** Service images are named after the English page URLs:
  `laser-hair-removal.webp`, `card-lpg-massage-480.webp`, `hifu-treatment-560.webp`. The
  Russian version uses the very same files — there are not two sets of images.

- **🌿 Preview and production from one build.** The `base_path` parameter prefixes
  asset links for the GitHub Pages project-path preview and stays empty on the live
  domain — SEO URLs are always absolute regardless. `CNAME` is placed into the
  artifact so deploys never drop the custom domain.

- **🤖 `llms.txt` for AI assistants.** The generator publishes a machine-readable site
  map following the [llmstxt.org](https://llmstxt.org) standard — categories, services
  and contacts.

### 📁 Project structure

```
.
├─ generator/                 # Static site generator (Python)
│  ├─ build.py                #   build orchestrator
│  ├─ schema.py               #   JSON-LD (schema.org) assembly
│  ├─ locales.py · routes.py  #   site languages and the page × language route table
│  ├─ overlay.py              #   translation overlay on the Russian master
│  ├─ translation*.py         #   translation data, pair-of-strings autotest, lock
│  ├─ translation_status.py   #   what is still untranslated
│  ├─ typography.py           #   non-breaking spaces at render time
│  ├─ long_words.py           #   soft hyphens in price-list words of 20+ letters
│  ├─ indexnow.py             #   key file and changed pages for IndexNow
│  ├─ check_prices.py         #   price parity test
│  ├─ check_headings.py       #   heading hierarchy check
│  ├─ check_fonts.py          #   font subset coverage
│  ├─ check_images.py         #   image and srcset integrity
│  ├─ check_contacts.py       #   contact links
│  ├─ check_i18n.py           #   languages: hreflang, page pairs, links, Cyrillic
│  ├─ check_layout.py         #   "Popular", narrow screens and the header at the menu breakpoint (1199/1200 px) of every page (Chrome)
│  ├─ check_layout.js         #   in-browser measurement of one page at a narrow width
│  ├─ check_header_fit.py     #   header rules: the menu fits from 1200 px, a burger below
│  ├─ check_header_fit.js     #   in-browser measurement of the header of one page
│  ├─ make_brand_assets.py    #   one-off favicon and preview generation from the logo
│  ├─ data/
│  │  ├─ site.yml             #   business, contacts, config, languages, IndexNow
│  │  ├─ content.yml          #   copy, FAQ, taxonomy
│  │  ├─ prices.json          #   price reference (source of truth)
│  │  ├─ README.md            #   where else prices appear (Google, Instagram, Telegram)
│  │  └─ locales/             #   ru.yml · en.yml (interface, slugs) and en/ (overlay
│  │                          #   content.yml, prices.yml, glossary.yml,
│  │                          #   pair_exceptions.yml, privacy.html)
│  ├─ templates/              #   Jinja2 templates and partials
│  └─ tests/                  #   build unit tests
│
├─ vn.neva.beauty/            # Generated site (served by GitHub Pages)
│  ├─ index.html · <services>/ · <categories>/      # Russian version
│  ├─ en/                     #   English version: the same pages, policy, 404
│  ├─ assets/  css · js · fonts · icons · img
│  ├─ favicon.svg · favicon.ico · apple-touch-icon.png · icon-192/512.png
│  ├─ sitemap.xml · llms.txt · site.webmanifest · CNAME · 404.html
│  ├─ <key>.txt               #   IndexNow key file
│
├─ .github/workflows/deploy.yml   # CI/CD: build and deploy
└─ requirements.txt
```

### 🚀 Running locally

```bash
# 1. Dependencies
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Build the site into vn.neva.beauty/
python generator/build.py

# 3. Unit tests and pre-publish checks
python -m unittest discover -s generator/tests -t generator
cd generator && python check_prices.py && python check_headings.py \
  && python check_fonts.py && python check_images.py \
  && python check_contacts.py && python check_i18n.py && python check_layout.py

# 4. Local preview
cd ../vn.neva.beauty && python -m http.server 8000
# → http://localhost:8000 (Russian version), http://localhost:8000/en/ (English version)
```

Translation status — what is still untranslated and where string pairs disagree:

```bash
python generator/translation_status.py en
```

Which pages would go to IndexNow after a deploy: the built pages are compared with the
live site, nothing is sent to the service:

```bash
python generator/indexnow.py changed vn.neva.beauty
```

Favicons, app icons and the link preview card are generated from the logo ahead of
time and committed to the repository — a regular build does not touch them. They only
need regenerating when the logo changes (requires Pillow and macOS: the preview card
is rendered by the system `qlmanage`):

```bash
python generator/make_brand_assets.py
```

### ☁️ Deployment

A push to `main` triggers GitHub Actions: the workflow installs dependencies, runs the
unit tests and `build.py`, runs the checks (prices, headings, fonts, images, contact
links, languages), uploads the `vn.neva.beauty/` folder as an artifact and deploys it to
GitHub Pages. If any check fails, nothing reaches production.
The production domain `vn.neva.beauty` is wired up via `CNAME`.

After the deploy, the `indexnow` job reports to Bing and Yandex the addresses of pages
that changed against the live site; if nothing changed, the job is skipped. To send every
address, run the workflow manually with the `indexnow_all` flag. A failure of that job
does not turn the run red.

</details>

---

<p align="center">
  <sub>Development and design — jw-dev.pro. Procedure imagery — materials of the center.</sub><br>
  <sub>Hero photo: Adrian Motroc / Unsplash.</sub>
</p>
