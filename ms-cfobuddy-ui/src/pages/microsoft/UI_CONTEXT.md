# Microsoft Command Center — UI/UX Context

> Share this file with any developer working on the Microsoft Command Center dashboard.
> All values below are the **single source of truth**. Do not invent new values — extend this doc if needed.

---

## 1. Brand Identity

| Property | Value |
|---|---|
| Product name | Microsoft Command Center |
| Tagline | Financial Intelligence · The Everyday Everything App |
| Font (display) | `Outfit` — Google Fonts |
| Font (data/numbers) | `monospace` (system) |
| Tone | Professional, dense, data-first. No decorative elements. |

---

## 2. Color System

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
```

### Segment Brand Colors
```
Microsoft (primary)  #0078D4   → Overall tab, brand accent, CTA buttons (Microsoft Blue)
productivity         #0078D4   → Productivity & Business Processes segment (blue)
intelligent_cloud    #50E6FF   → Intelligent Cloud segment (cyan)
personal_computing   #FFB900   → More Personal Computing segment (amber)
```

### Status Colors
```
green   #00D87A   → Healthy / on target
amber   #FFB020   → Watch / slightly off target
red     #FF3D5A   → Critical / alert
```

### Usage Rules
- **Never** use white `#FFFFFF` as a background — always use bg scale
- **Never** use pure black text — always use t0/t1/t2
- Each segment **always** uses its own brand color for: tab active state, card left border, CTA button, chart line/area
- Status colors are **only** for SignalDot and DeltaBadge — not for decorative use

---

## 3. Typography

| Use case | Font | Size | Weight | Color | Transform |
|---|---|---|---|---|---|
| Page title | Outfit | 20px | 800 | `#E8FFF2` | none |
| Section heading | Outfit | 14px | 700 | `#E8FFF2` | none |
| KPI value (large) | monospace | 22px | 700 | `#E8FFF2` | none |
| KPI value (medium) | monospace | 12px | 700 | t0 | none |
| Card/section label | monospace | 9px | 400 | t2 | UPPERCASE |
| Tab label | monospace | 11px | 700 (active) / 400 | segment color / t2 | none |
| Subtitle / meta | monospace | 8–9px | 400 | t2–t3 | UPPERCASE |
| Delta badge | monospace | 9px | 400 | green or red | none |
| Nav brand name | Outfit | 14px | 800 | `#E8FFF2` | none |
| Body / pill text | monospace | 9–10px | 400 | t1 | none |

**Letter spacing rules:**
- All UPPERCASE monospace labels → `letterSpacing: ".1em"` to `".15em"`
- KPI values → no letter spacing
- Nav brand → `letterSpacing: "-.01em"`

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
| Segment KPI row (per tab) | `repeat(3, 1fr)` | 10px |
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
- Label: 9px mono UPPERCASE, t2
- Value: 22px mono bold, `#E8FFF2`
- Delta: DeltaBadge component below value
- Hover: slight translateY(-1px), border brightens to b2

### ChartCard
- No accent border (neutral)
- Title: 9px mono UPPERCASE, t2, margin-bottom 12px
- Children: Recharts ResponsiveContainer
- Chart heights: 110px (mini), 130px (standard), 140–148px (tall)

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
- Left border: 3px solid [segment color]
- Header row always visible: emoji + name + summary pills + signal + jump button + chevron
- Expanded: borderTop b0, 2-column grid (chart left, metrics right)
- Chevron rotates 180° when open (`transition: transform .2s`)

### Tab Bar
- Active tab: bottom border 2px solid [segment color], font-weight 700, color = segment color
- Inactive: no border, font-weight 400, color = t2
- Hover: color shifts to t0
- Tab order: Overall → Productivity & Business Processes → Intelligent Cloud → More Personal Computing (never reorder)

### Jump Button ("VIEW FULL →")
- Background: `[segment color] + "22"` (10% opacity)
- Border: `[segment color] + "44"` (25% opacity)
- Text: segment color, 9px mono
- On click: calls `setActiveTab(segmentName)` — navigates to that tab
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
Rule: gradient id must be unique per chart — use pattern `grad_[segmentKey]`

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

Left:   Logo mark (32px blue square) + Product name + tagline
Center: (empty or status pills)
Right:  LIVE badge + clock (PST timezone) + user avatar
```

**LIVE badge:**
- Background: `#0078D418` (Microsoft Blue at 9% opacity)
- Border: `#0078D433`
- Dot: 6px, Microsoft Blue, CSS pulse animation

**User avatar:**
- 32×32px circle
- Background: bg3
- Border: 1px solid b1
- Text: 9px mono, Microsoft Blue, role label (CEO / CFO / COO)

---

## 8. Data Formatting

Use the shared `fmt(value, type)` function for all displayed numbers:

| Type key | Output example | Use for |
|---|---|---|
| `"usdm"` | `$42.8M` | Revenue, Microsoft Cloud revenue, large dollar figures |
| `"usd"` | `$8.2` | Per-unit values, per-seat ARPU |
| `"pct"` | `18.2%` | Margins, rates, percentages |
| `"k"` | `485K` | Seats sold, active workloads |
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

## 10. Adding a New Segment Tab

If you need to add a new segment (e.g. Gaming, Devices):

1. Add a color entry in the `BRAND` object
2. Add a tab entry in `TabBar` with emoji + label + color
3. Add a `[SegmentName]Tab` component following the same structure as `ProductivityTab`
4. Add a card entry in the `segments` array inside `OverallTab`
5. Add the tab render in the root `MicrosoftCommandCenter` content switch
6. Do **not** change any existing tab's color, order, or structure

---

## 11. File Structure

```
ms-cfobuddy-ui/src/pages/microsoft/
├── page.tsx                     ← Route entry (do not edit)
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
│   ├── ProductivityTab.tsx
│   ├── IntelligentCloudTab.tsx
│   └── PersonalComputingTab.tsx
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
| Keep segment colors isolated | Use Intelligent Cloud cyan on More Personal Computing tab |
| Show `—` when data is null | Show `0`, `null`, or `undefined` |
| Use `lowerIsBetter` flag for cost metrics | Manually flip delta colors |
| Follow the 3-column KPI grid per tab | Mix 2 and 4 column grids within same tab |
| Dark backgrounds only | White or light backgrounds |
