# Microsoft Command Center — UI/UX Context

> Share this file with any developer working on the Microsoft Command Center dashboard.
> All values below are the **single source of truth**. Do not invent new values — extend this doc if needed.

---

## 1. Brand Identity

| Property | Value |
|---|---|
| Product name | Microsoft Command Center |
| Tagline | Financial Intelligence · The Everyday Everything App |
| Font (UI / body)    | `Inter` — weights 400 / 500 / 600 |
| Font (display / headings) | `Microsoft Community Solid` — weights 400 / 500 / 700 / 800 |
| Font (data / numbers) | `Inter` tabular-numerals (`font-variant-numeric: tabular-nums`) |
| Tone | Professional, dense, data-first. No decorative elements. |

### Fonts — source of truth

Both fonts are **served from Microsoft's own CDN**. Always preload them — do NOT
fall back to Google Fonts (Microsoft self-hosts a custom build of Inter).

```html
<link rel="preload" as="font" type="font/woff2" crossorigin
      href="https://assets.Microsoft.com/wp-content/uploads/media/fonts/Inter/Inter-Regular.woff2">
<link rel="preload" as="font" type="font/woff2" crossorigin
      href="https://assets.Microsoft.com/wp-content/uploads/media/fonts/Inter/Inter-Medium.woff2">
<link rel="preload" as="font" type="font/woff2" crossorigin
      href="https://assets.Microsoft.com/wp-content/uploads/media/fonts/Inter/Inter-SemiBold.woff2">
<link rel="preload" as="font" type="font/woff2" crossorigin
      href="https://assets.Microsoft.com/wp-content/uploads/media/fonts/Community/Microsoft_Community_Solid_EN-Bold.woff2">
```

`@font-face` declarations live in `CommandLayout.tsx` → `GLOBAL_CSS`.
CSS variables:

```css
--font-ui:      "Inter", system-ui, sans-serif;
--font-display: "Microsoft Community Solid", "Inter", sans-serif;
--font-mono:    "Inter", ui-monospace, monospace;   /* with font-variant-numeric: tabular-nums */
```

**The same fonts are used in both dark and light themes** — only colors change.

---

## 2. Color System — Dark Theme (default)

Activated when `<html>` has **no** `data-theme` attribute or `data-theme="dark"`.

### Background Scale (darkest → lightest)
```
bg0  #030B09   → Page background (outermost)
bg1  #071510   → Nav bar, sidebar, panel backgrounds
bg2  #0C1E14   → Cards, chart containers
bg3  #112819   → Nested items, pills, input backgrounds
```

### Border Scale
```
b0   #0F3020   → Default card border
b1   #1A4A2E   → Hover border, inner borders
b2   #256640   → Active/focus border
```

### Text Scale
```
t0   #D4F5E2   → Primary text (headings, values)
t1   #7EC99A   → Secondary text (labels, descriptions)
t2   #3D7A55   → Muted text (axis labels, section titles)
t3   #1C3D2A   → Very muted (disabled, placeholders)
heading #E8FFF2 → Page titles, KPI values (brightest mint-white)
```

---

## 2A. Color System — Light Theme

Activated when `<html data-theme="light">`. **Derived from Microsoft.com/sg** —
do not invent values.

### Background Scale (lightest → darkest)
```
bg0  #FFFFFF   → Page background, nav, sidebar
bg1  #FFFFFF   → Panel backgrounds (same as bg0 in light)
bg2  #F5F5F5   → Cards, chart containers
bg3  #E8E8E8   → Nested items, pills, input backgrounds
```

### Border Scale
```
b0   #DBDBDB   → Default card border
b1   #C2C2C2   → Hover border, inner borders
b2   #8C8C8C   → Active/focus border
```

### Text Scale
```
t0   #161A1D   → Primary text (headings, values) — Microsoft's brand near-black
t1   #292929   → Secondary text (labels, descriptions)
t2   #8C8C8C   → Muted text (axis labels, section titles)
t3   #A8A8A8   → Very muted (disabled, placeholders)
heading #0B0D0F → Page titles, KPI values (darkest)
```

### Microsoft green family (used for hover / pressed states in light theme)
```
Microsoft            #00B14F   → Primary CTA, brand accent (same in both themes)
Microsoft-hover      #009844   → Hover state for solid-fill green buttons
Microsoft-pressed    #007E38   → Active/pressed state
```

---

## 2B. Vertical Brand Colors (same in both themes)
```
Microsoft (primary)  #00B14F   → Overall tab, brand accent, CTA buttons
food            #FF6B2B   → MicrosoftFood vertical (orange)
car             #00B14F   → MicrosoftCar vertical (Microsoft green)
pay             #1B72E8   → MicrosoftPay vertical (blue)
```

## 2C. Status Colors (same in both themes)
```
green   #00D87A   → Healthy / on target
amber   #FFB020   → Watch / slightly off target
red     #FF3D5A   → Critical / alert (Microsoft uses #EE6352 on .com — keep #FF3D5A for dashboards as the higher-contrast variant)
```

### Usage Rules
- **Never** hardcode hex values in components — always use the CSS variables
  (`var(--bg2)`, `var(--t1)`, …). This is how theme switching works.
- Each vertical **always** uses its own brand color for: tab active state, card
  left border, CTA button, chart line/area.
- Status colors are **only** for SignalDot and DeltaBadge — not for decorative use.
- Brand + status colors are theme-independent (same hex in dark and light).
- The user toggles the theme via the sun/moon button in the left feature sidebar.
  Default = dark.

---

## 3. Typography

| Use case | Font | Size | Weight | Color | Transform |
|---|---|---|---|---|---|
| Page title | Microsoft Community Solid | 20px | 800 | heading | none |
| Modal title | Microsoft Community Solid | 17px | 700 | heading | none |
| Page subtitle (under H1) | monospace | 11px | 600 | t2 | UPPERCASE |
| Section heading — lg (card titles) | monospace | 13px | 700 | heading | UPPERCASE |
| Section heading — md (sub-section in card/modal) | monospace | 12px | 700 | t1 (or accent) | UPPERCASE |
| Section heading — sm (inner-card micro-label) | monospace | 10px | 700 | t1 (or accent) | UPPERCASE |
| Meta badge (next to heading: "3 OPEN", "LAST 7 DAYS") | monospace | 10px | 600 | t3 | UPPERCASE |
| KPI value (large) | monospace | 22px | 700 | heading | none |
| KPI value (medium) | monospace | 12px | 700 | t0 | none |
| Tab label | monospace | 11px | 700 (active) / 400 | vertical color / t2 | none |
| Delta badge | monospace | 9px | 400 | green or red | none |
| Nav brand name | Microsoft Community Solid | 14px | 800 | heading | none |
| Body / pill text | monospace | 12–13px | 400–500 | t0 / t1 | none |
| Status / priority pill (DONE, HIGH) | monospace | 8px | 700 | accent | UPPERCASE |

**Letter spacing rules:**
- Section headings (lg / md / sm) → `letterSpacing: ".05em"` (lg) or `".06em"` (md / sm). Tighter than before — the old `.1em–.15em` made small labels feel anemic.
- Meta badges → `letterSpacing: ".06em"`
- Page subtitle → `letterSpacing: ".08em"`
- KPI values → no letter spacing
- Nav brand & modal title → `letterSpacing: "-.01em"` (slight tightening for display weight)

### Section heading helpers

Don't hand-roll `fontSize: 9, color: BRAND.t2, letterSpacing: ".1em", textTransform: "uppercase"` again — that's the old, anemic style. Use the helpers in `MicrosoftCommandCenter.tsx`:

```js
sectionHeadingStyle({
  size: "lg" | "md" | "sm",     // 13 / 12 / 10 px — defaults to "md"
  color: BRAND.t1,              // base color when no accent
  accent: BRAND.amber,          // overrides color; use to colorize labels
  marginBottom: 8,              // optional bottom spacing
})

metaBadgeStyle({ color: BRAND.t3 })
```

**When to use which size:**
- `lg` — Dashboard-level card titles ("CEO Action Items · Today", "Recent Actions", "Vertical Breakdown", ChartCard headers, "AI Explanation"). Always pair with `color: BRAND.heading`.
- `md` — Sub-section inside a modal or card ("Key drivers", "Recommended actions", "Sources retrieved", "Action items", "Outlook", "CFO Comment", "AI Analysis").
- `sm` — Inner-card micro-labels ("Why this happened", "Action to take") that live inside an already-titled card and shouldn't compete with the parent label.

Accents are reserved for semantic colorization: amber for warnings/causes, green for actions/positives, vertical color for segment-scoped headings. Don't use accents on generic neutral section titles.

---

## 4. Spacing & Layout

### Page structure
```
┌──────────────────────────── Nav (56px height) ────────────────────────────┐
├──────────────────────────── Tab Bar (45px height) ────────────────────────┤
│                                                                            │
│   Content area — flex: 1, overflow: hidden, scrolls inside tab           │
│   Padding: 22px top/bottom, 24px left/right                              │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

### Grid system
| Layout | Columns | Gap |
|---|---|---|
| Summary KPI row (Overall) | `repeat(4, 1fr)` | 10px |
| Vertical KPI row (per tab) | `repeat(3, 1fr)` | 10px |
| Chart row (2-up) | `1fr 1fr` | 10px |
| Expanded card detail | `1fr 1fr` | 14px |

### Card anatomy
```
border-radius: 10px
padding: 12px 14px  (KPI card)
padding: 13px 15px  (Chart card)
border: 1px solid b0
border-top: 2px solid [accent color]   ← color accent always on top
background: bg2
```

### Section gap (flex column)
- Between major sections: `gap: 20px`
- Between cards in a grid: `gap: 10px`
- Between items inside a card: `gap: 5px` (KPI) / `gap: 8px` (list)

---

## 5. Component Patterns

### KpiCard
- Top border = accent color (2px)
- Label: `sectionHeadingStyle({ size: "sm" })` — 10px mono bold UPPERCASE, t1
- Value: 22px mono bold, heading
- Delta: DeltaBadge component below value
- Hover: slight translateY(-1px), border brightens to b2

### ChartCard
- No accent border (neutral)
- Title: `sectionHeadingStyle({ size: "lg", color: BRAND.heading, marginBottom: 12 })` — 13px mono bold UPPERCASE
- Children: Recharts ResponsiveContainer
- Chart heights: 110px (mini), 130px (standard), 140–148px (tall)

### Section header row (dashboard card)
Top row of every card on the dashboard. Layout: `display: flex, alignItems: center, gap: 10`.
```
[ Section Heading (lg) ] [ … meta badge → ] [ ↻ icon button ]
```
- Heading: `sectionHeadingStyle({ size: "lg", color: BRAND.heading })`
- Meta badge: `metaBadgeStyle()` with `marginLeft: "auto"` so it pins right
- Icon button: `iconBtnStyle(disabled)` — 28×28, radius 7
- Never use the old 9px t2 mono label here; the eye reads it as decoration instead of a heading.

### SignalDot
- 7×7px circle
- Color: green/amber/red based on status
- Always has `boxShadow: 0 0 6px [same color]` glow effect
- Appears in: nav signals row, expandable card rows

### DeltaBadge
- Format: `▲ +2.1% MoM` or `▼ -0.3 MoM`
- Green = good direction, Red = bad direction
- `lowerIsBetter` flag flips the color logic (e.g. burn rate, default rate)

### ExpandableCard (Overall tab)
- Left border: 3px solid [vertical color]
- Header row always visible: emoji + name + summary pills + signal + jump button + chevron
- Expanded: borderTop b0, 2-column grid (chart left, metrics right)
- Chevron rotates 180° when open (`transition: transform .2s`)

### Tab Bar
- Active tab: bottom border 2px solid [vertical color], font-weight 700, color = vertical color
- Inactive: no border, font-weight 400, color = t2
- Hover: color shifts to t0
- Tab order: Overall → MicrosoftFood → MicrosoftCar → MicrosoftPay (never reorder)

### Jump Button ("VIEW FULL →")
- Background: `[vertical color] + "22"` (10% opacity)
- Border: `[vertical color] + "44"` (25% opacity)
- Text: vertical color, 9px mono
- On click: calls `setActiveTab(verticalName)` — navigates to that tab
- Never use a full opaque background for this button

---

## 6. Charts (Recharts)

### Axis style (use `TICK` constant)
```js
{ fontFamily: "monospace", fontSize: 9, fill: "#3D7A55" }
```
Always: `axisLine={false}` `tickLine={false}`

### Tooltip style
```js
backgroundColor: "#0C1E14"
border: "1px solid #1A4A2E"
borderRadius: 6
fontFamily: "monospace"
fontSize: 10
color: "#D4F5E2"
```
Always use the shared `CT` (CustomTooltip) component — never write inline tooltips.

### Chart types by use case
| Data type | Chart | Notes |
|---|---|---|
| Time series trend | `AreaChart` | With gradient fill, strokeWidth 2, dot={false} |
| Comparison over time | `LineChart` | Multiple lines, Legend, strokeDasharray for secondary |
| Category breakdown | `BarChart` | `radius={[4,4,0,0]}` for vertical, `radius={[0,4,4,0]}` for horizontal |
| Part-of-whole | `PieChart` | Donut style: innerRadius 28, outerRadius 50, paddingAngle 3 |

### Area gradient pattern (use this for every AreaChart)
```jsx
<defs>
  <linearGradient id="uniqueId" x1="0" y1="0" x2="0" y2="1">
    <stop offset="5%"  stopColor={color} stopOpacity={0.25} />
    <stop offset="95%" stopColor={color} stopOpacity={0} />
  </linearGradient>
</defs>
```
Rule: gradient id must be unique per chart — use pattern `grad_[verticalKey]`

### Chart heights
```
Mini (expanded cards): 110px
Standard (2-column):   130px
Tall (full width):     140–148px
```

---

## 7. Nav Bar

```
Height: 56px
Background: bg1
Border-bottom: 1px solid b0
Padding: 0 24px

Left:   Logo mark (32px green square) + Product name + tagline
Center: (empty or status pills)
Right:  LIVE badge + clock (SGT timezone) + user avatar
```

**LIVE badge:**
- Background: `#00B14F18` (Microsoft green at 9% opacity)
- Border: `#00B14F33`
- Dot: 6px, Microsoft green, CSS pulse animation

**User avatar:**
- 32×32px circle
- Background: bg3
- Border: 1px solid b1
- Text: 9px mono, Microsoft green, role label (CEO / CFO / COO)

---

## 8. Data Formatting

Use the shared `fmt(value, type)` function for all displayed numbers:

| Type key | Output example | Use for |
|---|---|---|
| `"usdm"` | `$42.8M` | Revenue, GMV, large dollar figures |
| `"usd"` | `$8.2` | Per-unit values, fare, AOV |
| `"pct"` | `18.2%` | Margins, rates, percentages |
| `"k"` | `485K` | Orders/day, trips/day |
| `"m"` | `12.4M` | User counts in millions |
| `"mo"` | `14.2 mo` | Runway in months |

**Rules:**
- Always use `fmt()` — never format numbers inline
- Null/undefined always renders as `—` (em dash)
- Currency is always USD ($) — not local currency in charts

---

## 9. Animations & Transitions

| Element | Animation |
|---|---|
| Tab switch | Instant (no animation — content is fast) |
| Expandable card open/close | Height handled by conditional render; chevron: `transition: transform .2s` |
| Hover on card | `transition: all .15s`, `translateY(-1px)` |
| Hover on button | `transition: all .15s`, border color change |
| LIVE dot in nav | `@keyframes pulse` — opacity 0.5→1→0.5, 2s infinite |
| KPI flash on update | `flash-update` keyframe — background flash from green tint back to bg2 |

**Rule:** No entrance animations on page load. No skeleton loaders. No slide-in transitions between tabs. Keep it instant and snappy.

---

## 10. Adding a New Vertical Tab

If you need to add a new vertical (e.g. MicrosoftMart, MicrosoftExpress):

1. Add a color entry in the `BRAND` object
2. Add a tab entry in `TabBar` with emoji + label + color
3. Add a `[VerticalName]Tab` component following the same structure as `MicrosoftFoodTab`
4. Add a card entry in the `verticals` array inside `OverallTab`
5. Add the tab render in the root `MicrosoftCommandCenter` content switch
6. Do **not** change any existing tab's color, order, or structure

---

## 11. File Structure

```
starva-fe/app/Microsoft/
├── page.tsx                     ← Next.js route (do not edit)
├── UI_CONTEXT.md                ← This file
└── components/
    └── MicrosoftCommandCenter.tsx    ← Single source of all UI logic
```

When the component grows large, split into:
```
components/
├── MicrosoftCommandCenter.tsx        ← Root layout + state only
├── tabs/
│   ├── OverallTab.tsx
│   ├── MicrosoftFoodTab.tsx
│   ├── MicrosoftCarTab.tsx
│   └── MicrosoftPayTab.tsx
├── shared/
│   ├── KpiCard.tsx
│   ├── ChartCard.tsx
│   ├── SignalDot.tsx
│   └── DeltaBadge.tsx
└── data/
    └── mockData.ts              ← All mock data centralized here
```

---

## 12. Do's and Don'ts

| Do | Don't |
|---|---|
| Use `BRAND` constants for all colors | Hardcode hex values inline |
| Use `fmt()` for all numbers | Format numbers with `.toFixed()` inline |
| Use shared `CT` for all tooltips | Write custom tooltip styles per chart |
| Use `sectionHeadingStyle({ size })` for headings | Hand-roll `fontSize: 9, mono, .1em, uppercase` again — the old anemic pattern |
| Use `metaBadgeStyle()` for chips next to headings | Reuse the heading style for "3 OPEN" / "LAST 7 DAYS" — they should be subordinate |
| Pick the heading `size` from the meaning (`lg` = card, `md` = section, `sm` = inner) | Pick a size to "look right" — the hierarchy is the message |
| Keep vertical colors isolated | Use MicrosoftFood orange on MicrosoftCar tab |
| Show `—` when data is null | Show `0`, `null`, or `undefined` |
| Use `lowerIsBetter` flag for cost metrics | Manually flip delta colors |
| Follow the 3-column KPI grid per tab | Mix 2 and 4 column grids within same tab |
| Theme via CSS variables (`var(--bg2)`) | Hardcode one theme's hex values inline |
