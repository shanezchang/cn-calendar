---
name: cn-calendar
description: Official-source, zero-duplication Chinese calendar ICS subscription reference and interactive year explorer
archetype: swiss-precision
colors:
  light:
    ground: "#f3f2ee"
    surface: "#eceae3"
    surface-elevated: "#faf9f6"
    ink: "#141517"
    ink-secondary: "#42454a"
    ink-muted: "#5a5e65"
    rule: "#d3d0c8"
    rule-strong: "#b8b4a9"
    vermilion: "#b83227"
    vermilion-hover: "#99261d"
    teal: "#0b6e58"
    indigo: "#205ea6"
    ochre: "#8f5c00"
  dark:
    ground: "#131312"
    surface: "#1b1b19"
    surface-elevated: "#232320"
    ink: "#eceae4"
    ink-secondary: "#b5b3ab"
    ink-muted: "#94928a"
    rule: "#2d2d29"
    rule-strong: "#44433d"
    vermilion: "#e05a4d"
    vermilion-hover: "#ea7064"
    teal: "#38b99e"
    indigo: "#5c9be0"
    ochre: "#dba43b"
typography:
  display: "Geist, -apple-system, BlinkMacSystemFont, PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif"
  body: "Geist, -apple-system, BlinkMacSystemFont, PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif"
  mono: "Geist Mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
rounded:
  sm: "4px"
  md: "8px"
  lg: "12px"
---

# cn-calendar Design System (`DESIGN.md`)

Visual identity, semantic tokens, layout contract, and motion budget for `docs/` (`https://shanezchang.github.io/cn-calendar/`).

## 1. Visual World — Swiss Almanac Reference Sheet

`cn-calendar` merges the precision of a Swiss technical specification sheet with the clarity of a printed Chinese almanac: warm archival paper in light mode, warm charcoal in dark mode, `1px` architectural hairlines, vermilion seal red reserved for primary subscription actions and statutory rest badges, and an interactive year ledger right in the first viewport so visitors can verify exact dates and zero-duplication rules before subscribing.

### What This System Refuses
- No indigo-purple SaaS gradients, glowing background blobs, pulse animations, or decorative glassmorphism over reading text
- No emojis as UI chrome and no mixed hand-drawn SVG styles alongside the locked **Tabler Icons** stroke pack (`stroke-width="1.75"`)
- No ALL-CAPS eyebrow labels above every heading, arbitrary `01 / 02 / 03` numbering on non-sequential blocks, or redundant `<hr>` dividers
- No pure `#000000` dark canvas, vague poetic CSS token names, `transition: all`, `font-weight` hover jitter, or blocking `fonts.googleapis.com` links

## 2. Semantic Palette & Verified WCAG 2.2 AA Contrast

| Token | Light | Dark (`[data-theme="dark"]`) | Semantic Role |
|---|---|---|---|
| `--ground` | `#f3f2ee` | `#131312` | Primary page canvas |
| `--surface` | `#eceae3` | `#1b1b19` | Recessed panels and table headers |
| `--surface-elevated` | `#faf9f6` | `#232320` | Interactive cards, active pills, code bars (`+1px` top inner specular highlight in dark mode) |
| `--ink` | `#141517` | `#eceae4` | Primary headings and calendar event titles (`> 15:1`) |
| `--ink-secondary` | `#42454a` | `#b5b3ab` | Body copy and descriptions (`> 8.5:1`) |
| `--ink-muted` | `#5a5e65` | `#94928a` | Dates, counts, and metadata (`> 5.0:1`) |
| `--rule` / `--rule-strong` | `#d3d0c8` / `#b8b4a9` | `#2d2d29` / `#44433d` | `1px` structural grid rules and control borders |
| `--vermilion` | `#b83227` | `#e05a4d` | Primary CTA, statutory rest tag, active focus anchor |
| `--teal` | `#0b6e58` | `#38b99e` | Verified state, copied confirmation, makeup workday contrast pair |
| `--indigo` | `#205ea6` | `#5c9be0` | Traditional lunar festival layer indicator |
| `--ochre` | `#8f5c00` | `#dba43b` | 24 solar terms layer indicator |

## 3. Typography & Spacing Scale

- **Self-hosted variable fonts**: `docs/fonts/geist-latin.woff2` (`400–700`) and `docs/fonts/geist-mono-latin.woff2` (`400–600`) with `font-display: swap` and bundled OFL licenses.
- **Scale**: Hero title `clamp(2rem, 3.2vw, 2.75rem)` (`-0.03em` tracking, `1.08` line-height, `text-wrap: balance`); section title `1.125rem`; body `0.9375rem` (`1.6` line-height, `text-wrap: pretty`, `max-width: 62ch`); metadata & URLs `0.8125rem` mono with `font-variant-numeric: tabular-nums`.
- **Spacing**: Strictly 4px grid (`4 / 8 / 12 / 16 / 20 / 24 / 32 / 48`). Nested controls obey $R_{\text{inner}} = \max(0, R_{\text{outer}} - P)$ (`12px` card with `8px` pad -> `4px` inner pill; `8px` toolbar with `4px` pad -> `4px` inner tab).

## 4. Layout Topology

- **Max width**: `1160px` centered sheet with sticky `56px` masthead (`cn-calendar` mark left, anchor nav + Light/Dark toggle + GitHub link right, scroll-driven `2px` vermilion vernier).
- **Asymmetric First Viewport (`40% / 60%`, collapses to single column below `920px`)**:
  - Left column: Concise positioning, primary `all.ics` subscription box (Copy URL + Google Calendar + Apple `webcal://`), and compact provenance readout.
  - Right column: Live interactive **Year & Layer Explorer** (`2025–2030+`, `All / 休 / 班 / 农历 / 节气`, URL-synced via `?year=&layer=&theme=`) rendering real events from `events.json` so visitors inspect exact deduplication behavior immediately.
- **Below Fold**: Full 6-feed subscription matrix + compact deduplication & official `gov.cn` / HKO provenance ledger.

## 5. Interaction & Motion Budget

- **0ms Instant Zone**: Year tabs and layer filter toggles switch data immediately without sluggish entrance delays.
- **Micro-Feedback (`140ms–180ms` `--ease-out-quint`)**: Tactile `:active { transform: scale(0.97) }` on buttons (`touch-action: manipulation`, `user-select: none`); blur-bridge swap on `Copy URL ↔ Copied` with locked button width (`min-width: 92px`); `aria-live="polite"` status announcement.
- **Accessibility**: Visible `2px` `:focus-visible` ring (`--teal`), `color-scheme` + `<meta name="theme-color">` theme sync, external `app.js` (zero inline scripts), full `@media (prefers-reduced-motion: reduce)` support.
