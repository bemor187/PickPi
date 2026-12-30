# HANDOFF

**Claim rule (owner, 2026-12-30):** before changing any file, check open issues and PRs for an active `CLAIM` comment on it and post your own `CLAIM` comment first. The first claim on a file wins; if it is taken, pick another task. Rules: `AGENT_CLAIMS.md`. Shared logs (`HANDOFF.md`, `promotion.md`) are never claimed: add only your own entry.

**Standing rule for every agent:** before starting, read `docs/PROJECT_STATUS.md`. After each work session:
1. Update `docs/PROJECT_STATUS.md` with new verified facts, phase status and open questions.
2. Update `promotion.md` with what changed, what works, what's next, and honest limits.
3. Rewrite this file with the current state, and keep this rule at the top.

## Current state (2026-12-01)

- Software v0.1 is pushed and tested in simulation only. Nothing has run on hardware.
- Next actions:
  - **SolidWorks agent:** run `docs/CAD_EXPORT_SPEC.md` (STLs, STEPs, renders, manifest → `cad/`).
  - **User:** Phase 0 decision (V4 only, or also a beginner arm); then order parts for the reference build.
  - **Claude:** can start Phase 5 (installer, web panel, gripper firmware) and the Phase 6 guide skeleton.
- Don't re-investigate the things listed under "Verified facts" in `docs/PROJECT_STATUS.md`, especially the missing STLs and the GitHub/CAD limits of cloud sessions.
