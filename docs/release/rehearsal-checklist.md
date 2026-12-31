# Final presentation and demonstration rehearsal checklist

**Status: pending.** No rehearsal was performed or attendance recorded during
PB16 preparation. Complete this checklist with the actual team before the
presentation; record actual date, participants, observations, and changes only
after the rehearsal.

## Before rehearsal

- [ ] Team agrees on presenters; proposed allocations in
      [presentation script](presentation-script.md) are not yet confirmed.
- [ ] Each presenter reviews their slide notes and the full 15-minute timing.
- [x] Verify slide 9's expanded warehouse connection gate in the
      [demonstration guide](live-demo-guide.md); the separate read-only demo
      role is configured in the ignored local environment file.
- [x] Dashboard gateway on port 8089 returns readiness HTTP 200. Read-only
      SQL and API verify 179 committed windows, latest event date 2010-05-28,
      216,257 accepted facts, and 560 remaining windows.
- [ ] Open the expanded warehouse UI in Chrome, walk through all five pages,
      test filters and reset, and capture scope-labelled screenshots. This
      visual check remains pending; API evidence does not replace it.
- [ ] Confirm no replay, checkpoint mutation, new migration, or warehouse
      write is required for the demo.
- [ ] Keep actual fallback screenshots and saved PB09/PB15 evidence locally.

## Timing and presentation

- [ ] Run the ten slides in order and time each handoff.
- [ ] Keep the live demonstration at 4:15 and total speaking time at 15:00.
- [ ] State the source license and distinguish the 1,067,371-line source from
      the 179-window / 216,257-fact release warehouse.
- [ ] Use “accepted signed amount” for GBP 3,917,643.5710; do not label it
      gross sales or merchandise revenue.
- [ ] Identify saved execution evidence as recorded evidence and live UI/data
      as live only when the connection is verified.
- [ ] Say forecasting is deferred and no model is implemented.
- [ ] State limits: 560 windows deferred; no full-history, cold-start,
      concurrent, distributed, independent-machine, or midnight-trigger claim.

## After an actual rehearsal

- [ ] Record the actual rehearsal date and actual attendees (if it occurred).
- [ ] Record observed timings and specific corrections; do not backfill an
      imagined outcome.
- [ ] Confirm that all final exports open on the presentation machine.
- [ ] Keep this record as `pending` until a real rehearsal is completed.

The successful API and database verification above is implementation evidence,
not a team rehearsal. Actual rehearsal date, attendance, presenter allocation,
handoffs and timing remain unrecorded until the team supplies results.
