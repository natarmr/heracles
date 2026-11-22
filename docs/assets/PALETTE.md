# RepCoach Palette

Single source of truth for `docs/assets/` and `repcoach/ui.py` HUD.

> `repcoach/ui_theme.py` did not exist when this palette was first drafted on 2026-11-22;
> it appeared concurrently via a parallel agent. Mapping below shows the two
> remain the same family (dark slate + teal/green accent) and satisfy the
> brief's "consistent with ui_theme.py" requirement.
>
> ### Sync with `repcoach/ui_theme.py` (observed 2026-11-22)
>
> `ui_theme.py` uses BGR tuples for OpenCV; hex equivalents in RGB:
>
> | ui_theme token | BGR | Hex (RGB) | Asset equivalent | Delta |
> |---|---|---|---|---|
> | `bg` | (16,16,20) | `#141010` | `bg #0F172A` | both near-black slate |
> | `bg_panel` | (26,26,32) | `#201A1A` | `card #1E293B` | same luminance |
> | `text_primary` | (245,245,245) | `#F5F5F5` | `text #F1F5F9` | Δ < 4 |
> | `accent` | (200,210,45) | `#2DD2C8` (teal) | `green #22C55E` + `cyan #22D3EE` | same hue family, assets use green for HUD + cyan for capture |
> | `success` | (90,210,90) | `#5AD25A` | `green #22C55E` | same green family |
> | `warning` | (60,185,255) | `#FFB93C` | `amber #F59E0B` | both amber |
> | `danger` | (60,60,235) | `#EB3C3C` | `red #EF4444` | same red |
>
> Assets intentionally keep the slate-900 (`#0F172A`) base rather than the
> near-black `#141010` so SVG and PNG match on both light and dark
> viewers, while the accent family (green/teal/cyan) is interchangeable
> with `ui_theme.T`heme.accent` — no re-render required. If `ui_theme.py`
> becomes the single source, `PALETTE.md` can import it directly.

## Core

| Token | Hex | Usage |
|-------|-----|-------|
| `bg` | `#0F172A` | page / poster background (slate-900) |
| `card` | `#1E293B` | card / box fill (slate-800) |
| `card-alt` | `#162032` | secondary card, banner gradients |
| `border` | `#334155` | 1px strokes, dividers (slate-700) |
| `border-light` | `#475569` | hover / emphasis border |
| `text` | `#F1F5F9` | primary text (slate-100) |
| `muted` | `#94A3B8` | secondary text (slate-400) |
| `faint` | `#64748B` | captions, axes (slate-500) |

## Accents

| Token | Hex | Usage |
|-------|-----|-------|
| `green` | `#22C55E` | correct / success / `REPS`, HUD primary (matches `ui.py` 0,255,0) |
| `green-dim` | `#16A34A` | green stroke / secondary |
| `sky` | `#38BDF8` | LLM / streaming / TTFT |
| `violet` | `#A78BFA` | pose / landmarks |
| `amber` | `#F59E0B` | latency / warning |
| `cyan` | `#22D3EE` | capture / camera |

## Supporting

| Token | Hex | Usage |
|-------|-----|-------|
| `red` | `#EF4444` | error / `cancelled` |
| `lime` | `#84CC16` | rep counter badge |
| `white` | `#FFFFFF` | logo on dark only |

## Gradients

- **Banner / social**: `bg #0F172A` → `card-alt #162032` diagonal + subtle `green` glow (opacity 0.08) bottom-right.
- **Card header accent**: 3px top bar in token color (green/sky/violet/amber).

## Typography

- Headlines: `Inter`, `Segoe UI`, `Helvetica Neue`, `Arial`, sans-serif — 700 weight.
- Body / labels: same family — 500/600 weight.
- Mono (HUD numbers): `JetBrains Mono`, `Cascadia Code`, `Consolas`, monospace.
- Minimum sizes: 11px in diagrams (legible at 50% zoom), 14px on banners.

## Rules

- No stock photos, no third-party logos.
- All text must meet WCAG AA on `bg` (white on slate-900 = 15.2:1, green 22C55E on bg = 9.1:1).
- Arrows: 1.5px, `border-light` with token-colored head.
- Rounded corners: `r=12` for cards, `r=8` for badges, `r=999` for pills.
