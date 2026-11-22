# docs/assets — RepCoach visuals

All assets are vector-first: **SVG is the source of truth**, PNG is a Pillow export at native size for places that cannot render SVG (README, social previews, slides, favicon). One palette drives everything — see `PALETTE.md`.

No stock photos, no third-party logos, no invented numbers. Placeholders are explicitly marked `[PLACEHOLDER]`.

## Palette

`PALETTE.md` — single source of truth (`bg #0F172A`, `card #1E293B`, `green #22C55E`, `sky #38BDF8`, `violet #A78BFA`, `amber #F59E0B`, `cyan #22D3EE`). If `repcoach/ui_theme.py` is added later, it should mirror these tokens so code HUD and assets stay in sync.

## Assets

| File | Size | What it is | Where it is used |
|------|------|------------|------------------|
| `architecture.svg` / `.png` | 1200×720 | Clean architecture diagram: `main.py` orchestration → `capture.Capture` → `pose.PoseEstimator` (+ `angles.py`) → `reps.RepCounter` → `coach.Coach` → `llm.LLMClient` (Mock / Live Kimi via Cerebras) → `speak.Speaker`. Bottom row: `config.Settings`, `metrics.SessionLogger` → `logs/*.jsonl`, `ui.HUD`, `server.py` (stub, Milestone 6 — dashed). Arrows show per-frame flow `Capture.read() → estimate() → angles → RepCounter → build_prompt() → stream() → say()` and side connections (config, metrics, HUD). Matches `PLAN.md` and `docs/HANDOFF.md`. | README, `PLAN.md` figure, slides, handoff |
| `timeline.svg` / `.png` | 1200×680 | Per-rep latency timeline: three lanes (Rep 1 mock happy path, Rep 2 contested/superseded, Rep 3 live Kimi slow). Segments: `pose` (≈32 ms measured synthetic), `stats` (2–4 ms), `LLM TTFT`, `stream remainder`, `speech` (~600 ms pyttsx3), plus queue-wait hatching and a red `next rep — deadline` line. Bottom boxes: **Measured mock** (TTFT median 30.5 ms, worst 58.2 ms; total median 88.6 ms, worst 140.2 ms; tok/s median 111.7, worst 64.2 min — `n=10` 2026-11-22), **Measured live Kimi** (TTFT 4372 / 8876 ms, total 4375 / 8885 ms, 2 successes / 14 failures 429+timeout, model `moonshotai-kimi-k3.1-pro-trial`), **Budget & clocks** (frame_to_ttft from rep frame, pose on frame thread by design, cue ≤10 words, speech drops if stale). Footnote calls out estimates vs real samples and that tok/s worst = min. | README performance section, slides, blog |
| `banner.svg` / `.png` | 1600×900 | Banner for README hero and 16:9 slides. Dark slate with green/blue glows, squat-angle mark, **RepCoach** wordmark, tagline *“Real-time form, spoken before the next rep.”*, three HUD pills (HUD every frame · Pipeline · Platform seams), and a CLI CTA `python main.py --source clip.mp4` + `or --synthetic --headless`. | README hero, slide cover, docs header |
| `social.svg` / `.png` | 1200×630 | Open Graph / Twitter social card (1.91:1). Same identity as the banner but rearranged for small-size legibility: mark + wordmark top-left, divider, two-column body (How it works · Pipeline / Four seams → Pi ready), no tiny text. | `og:image` / `twitter:image`, link unfurls |
| `logo.svg` / `.png` | 512×512 | Small logo / mark / favicon source. Circular slate chip with a side-view squat figure whose knee angle forms the “R”, violet angle arc, and a green `10` badge (the cue word limit). Legible at 32 px; also exported as `favicon.png` (64×64) for browser tabs. Monochrome-safe (works on `#0F172A` or white). | Favicon, app icon, slide corner mark, banner mark |

### Favicon

`favicon.png` (64×64, LANCZOS downscale of `logo.png`) — included for convenience; the SVG `logo.svg` remains the canonical source.

## Regeneration

SVGs are hand-authored and can be re-exported without external SVG rasterizers (no `cairosvg` required) using Pillow:

```powershell
.\.tools\python\python.exe docs/assets/__generate_pngs.py  # if present
# or: python docs/assets/__generate_pngs.py
```

If the generator script is not checked in, PNGs can be regenerated from any SVG → PNG tool at the native `viewBox` size listed above. Keep text legible at 50% zoom (≥11 px in diagrams, ≥14 px on banners) and do not change the palette without updating `PALETTE.md`.

## Legibility & accessibility

- WCAG AA on `bg #0F172A`: white 15.2:1, green `#22C55E` 9.1:1.
- All type is `Inter`/`Segoe UI`/`Helvetica Neue`/`Arial` sans + `JetBrains Mono`/`Cascadia Code`/`Consolas` mono, with system fallbacks — no web-font load required.
- No invented numbers: every numeric label cites `HANDOFF.md`/`DEVLOG.md` or is marked `[PLACEHOLDER cadence ≈1–2 s]`.
