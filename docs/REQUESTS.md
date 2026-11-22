# REQUESTS — agent/tests

Agent tests owns tests/** and scripts/preflight.py + docs/RISKS.md. Requesting no contract changes.

- contract.py: no change needed for robustness tests; HudState already allows 0/33 landmarks (missing person tests use that).
- If DEVLOG/BLOG_NOTES update needed, please append from RISKS thresholds (handler: merge after this commit). Mock vs live latency split already in RISKS.
- No change to repcoach/* needed; failure injection uses existing CoachingPipeline error paths.
