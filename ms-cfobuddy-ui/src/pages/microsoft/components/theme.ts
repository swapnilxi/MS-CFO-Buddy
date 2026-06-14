// @ts-nocheck
/**
 * Shared theme palette — Microsoft Fluent 2 Design System.
 *
 * Theme-dependent values (backgrounds / borders / text) point at CSS variables
 * defined in `CommandLayout.tsx`'s GLOBAL_CSS, under `:root` (dark) and
 * `:root[data-theme="light"]` (light). Toggling `documentElement.dataset.theme`
 * swaps the entire palette without re-rendering any component.
 *
 * Brand + status colors are theme-independent — same hex in both modes.
 */

/* Theme-dependent — these strings emit `var(--xxx)` so components inherit
   the active theme automatically. */
const THEMED = {
  bg0:     "var(--bg0)",
  bg1:     "var(--bg1)",
  bg2:     "var(--bg2)",
  bg3:     "var(--bg3)",
  bg4:     "var(--bg3)",   // legacy alias — same as bg3
  b0:      "var(--b0)",
  b1:      "var(--b1)",
  b2:      "var(--b2)",
  t0:      "var(--t0)",
  t1:      "var(--t1)",
  t2:      "var(--t2)",
  t3:      "var(--t3)",
  heading: "var(--heading)",
  /* Font families — Fluent 2 / Microsoft system fonts */
  fontUi:      "var(--font-ui)",
  fontDisplay: "var(--font-display)",
  fontMono:    "var(--font-mono)",
} as const;

/* Theme-independent brand + status. Direct hex so
   that alpha-suffix patterns like `${C.primary}18` still work. */
const BRAND = {
  /* Microsoft primary */
  primary:     "#0078D4",   // Microsoft Blue — primary CTA, accent
  primaryHover:"#106EBE",   // hover for solid-fill blue CTA
  primaryPressed:"#005A9E", // active / pressed

  /* Vertical accents (for data charts) */
  food:    "#E74856",   // Intelligent Cloud vertical (warm red)
  car:     "#0078D4",   // Productivity vertical (blue)
  pay:     "#8764B8",   // More Personal Computing vertical (purple)
} as const;

const STATUS = {
  green:   "#107C10",   // healthy / on target (MS green)
  amber:   "#FFB900",   // watch / slightly off target
  red:     "#D13438",   // critical / alert (MS red)
} as const;

export const C = { ...THEMED, ...BRAND, ...STATUS };

/* Tiny helper for components that want to toggle the theme. */
export type ThemeName = "dark" | "light";

export function applyTheme(theme: ThemeName) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = theme;
}

export function getStoredTheme(): ThemeName {
  if (typeof window === "undefined") return "light";
  try {
    const v = localStorage.getItem("cfo-theme");
    return v === "dark" ? "dark" : "light";
  } catch { return "light"; }
}

export function setStoredTheme(theme: ThemeName) {
  try { localStorage.setItem("cfo-theme", theme); } catch {}
}
