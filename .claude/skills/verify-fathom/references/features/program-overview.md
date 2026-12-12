# Program overview

`/programs/[programId]`, in `web/src/app/programs/[programId]/page.tsx`. A summary of one program at the evaluation instant.

## Sub-features

- title: system name above, h1 with the program name, "Evaluated at <date>", baseline name.
- control-status: `region "Control status"`, a "Control readiness" card beside "Requirement coverage" (3:2 on wide screens): a ring with percent met, "N gaps to close", "N of M controls met", and inline state links (Met, Gap, Waived, Out of scope) with counts. Gap is red when above 0. "All controls" links to the unfiltered list.
- requirement-coverage: one row per framework on the baseline, with a bar, percent covered and covered/total, a legend, and the definition behind an info icon (title + sr-only).
- gaps: up to 6 gap controls, each showing its first failed condition and linking to the control. "+ N more" appears beyond 6. "View all" goes to `controls?state=gap`. With no gaps but out-of-scope controls whose reason is `org_customer`, `org_subservice`, or `mixed`, the card lists those controls with the API reason instead of treating them as finished. Otherwise, with only `not_applicable` out of scope or all met/waived, a short empty state (no "met, waived, or out of scope" catch-all).
- cmmc-score: `region "CMMC score"` between the top cards and Gaps, only when `GET /programs/{id}/sprs` answers (a CMMC Level 2 program; 404 hides it). Shows "score / 110" with met and not-met counts, "POA&M eligible" or "not eligible" with the API's reasons and the conditional-status expiry, and the annual affirmation and three-year reassessment reminders with their due dates. All values come from the API.
- needs-attention: counts for failing tests, expiring evidence, expiring exceptions, open findings, open risks, and agent drafts.
- recent-jobs: the 3 newest jobs: type, status (failed jobs show the error title) with duration, date. "View all" goes to Jobs.

## How to get to it (user POV)

`/` redirects here. Or click Overview or the Fathom logo in the sidebar.

## Driving it

```bash
pnpm drive shot /programs/program--acme-platform-800-171
pnpm drive shot "/programs/program--acme-platform-800-171?at=2026-09-01"
pnpm e2e overview
```

- Metric links: `page.getByRole("region", { name: "Control status" }).getByRole("link", { name: /^Gap/ })`.
- Gap row: `page.getByRole("link", { name: /IAM-01/ })`.
- Fixture expectations for 800-171 today: 16 met, 6 gap, 1 waived, 2 out of scope (25 total).

## Gotchas

- Mock mode only: `sprsReports` in `web/src/mocks/fixtures/program.ts` gives the 800-171 program a canned CMMC report so the card renders; the 800-53 program has none and shows no card (`pnpm e2e overview`, shot `overview-cmmc`).

- The Gaps card shows its count as a badge beside the title, outside the `CardTitle`, so `getByText("Gaps", { exact: true })` still matches.
- The 800-53 program shares controls with 800-171, but its counts differ. Do not hardcode 800-171 numbers in a test that covers both.
- Motion: sections rise in staggered, bars grow, the ring draws, and numbers count up (`CountUp` in `src/components/motion.tsx`; only after in-app navigation, never on the first load). All of it is off under `prefers-reduced-motion`, which the Playwright config sets, so screenshots show final values. To see the motion, drive a context with `reducedMotion: "no-preference"`.
