# RetailInsight final release checklist

| Gate | Status | Evidence / condition |
| --- | --- | --- |
| PB01–PB15 implementation acceptance | Complete | Acceptance records report 88/93 core SP accepted. |
| PB16 report, editable source and PDF | Prepared for review | [Markdown source](final-report.md) and regenerated 19-page, selectable-text PDF; page count, headings, title, TOC and footer are checked in [PB16 execution evidence](../sprints/sprint-04/pb16-execution.md). |
| Ten-slide PPTX and PDF | Prepared for review | [Editable PPTX](RetailInsight_Presentation.pptx) has speaker notes; [10-page PDF](RetailInsight_Presentation.pdf) is raster-based from visually reviewed final slide renders. |
| Dataset attribution/license | Verified | UCI Online Retail II, DOI 10.24432/C5CG6D, CC BY 4.0. |
| Core implementation / optional ML distinction | Verified in materials | No forecast model or forecast metrics claimed; PB17–PB19 remain optional/deferred. |
| Bounded release reconciliation | Passed | 179 windows; 216,258 processed = 216,257 facts + 1 quarantine; GBP 3,917,643.5710 accepted signed amount. |
| TN03 / TN04 approved local targets | Passed in documented scope | 4.752 s / 458.33 ms overall p95; team target approval and Product Owner acceptance recorded. |
| Full-history and full-volume verification | Deferred | 560 windows remain; no full-history claim. |
| Expanded-warehouse API connectivity and metrics | Verified | Loopback gateway/API HTTP 200; read-only SQL and live aggregate response reconcile to PB15 release values. |
| Five-page expanded-warehouse browser walkthrough and screenshots | Pending manual verification | Browser-control connection was unavailable; capture new pages/screenshots at 8089 using the guide. Existing screenshots are from the 6,500-fact warehouse. |
| UI screenshot fallback | Available, scope-labeled | PB11–PB14 screenshots are from the 6,500-fact two-day development warehouse. PB15 replay/performance evidence is separate. |
| PB09 accelerated scheduler demonstration | Verified previously | Saved scheduler-triggered evidence. Normal midnight schedule remains unobserved. |
| Independent machine, cold-start, concurrency/distributed performance | Unverified | Explicitly retained as limitations. |
| Rehearsal | Pending | No rehearsal result or attendance invented. |
| Official lecturer submission date | Unconfirmed | Do not infer from internal calendar. |
| Secrets/generated data excluded | Verified in current worktree | No credential values, `.env`, workbook, staged/attempt data, or database backups are in the PB16 changes. Recheck before merge. |
| PB16 Product Owner acceptance | Pending | Do not count PB16 points until formal acceptance. |
| Commit/push/tag/release publication | Not performed | Requires later user action. |

**Current project state:** PB16 artifacts are prepared. Expanded warehouse
API connectivity and read-only analytics are verified; five-page browser
verification, expanded UI screenshots, and actual rehearsal remain pending.
PB16 remains pending and overall accepted core progress remains 88/93 SP.
