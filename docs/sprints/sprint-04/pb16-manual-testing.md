# PB16 manual acceptance testing

Target: the expanded warehouse dashboard at `http://localhost:8089` on
`feature/pb16-final-delivery`.

| Case | Result | Observed evidence |
| --- | --- | --- |
| TC01 — Service readiness and dashboard connection | PASS | Live readiness returned HTTP 200 with `status` and `database` both `ready`. The tester's Chrome screenshot in the conversation shows port 8089, the loaded Overview, 179 of 739 committed windows, and May 28, 2010 as the latest committed event. The requested local screenshot destination is `evidence/pb16-tc01-expanded-readiness.png`. |
| TC02 — Overview and KPI accuracy | PASS | The tester's Chrome screenshots show the inclusive 2009-12-01 through exclusive 2010-05-29 period and Overview values matching live API evidence: GBP 4,195,183.52 gross, GBP 3,976,073.58 net, GBP 219,109.94 cancellation magnitude, 8,591 orders, 2,702 identified customers, and 216,196 DQ11-clear lines. The screenshot also shows 37 processed-empty dates and 179/739 warehouse coverage. Requested local destination: `evidence/pb16-tc02-expanded-overview.png`. |

The same screenshot confirms readable chart labels and a visible April 27,
2010 readout. The displayed GBP 46,378.5800 gross and GBP 45,917.8800 net match
the live Overview API. The image establishes the displayed values. Individual
mouse, touch, and keyboard gestures were not observed separately.

## TC03 — Sales analytics and daily/monthly trends

**PASS.** The tester's initial Sales
analytics screenshot showed colliding daily date ticks and a repeated chip for
every daily value. The UI was then corrected to space daily ticks and remove
the long date/value list. The latest paired-bar design has been inspected in
Chrome: the tester's screenshots show the selected range Dec 1, 2009 through
May 29, 2010 (exclusive), 179 daily calendar dates, and paired gross/net bars.
Its May 28, 2010 readout shows GBP 21,880.6700 gross and GBP 17,246.5500 net;
both values match separate read-only API responses. The monthly screenshot
shows six paired groups from Dec 2009 through May 2010. Its May 2010 readout
shows GBP 648,881.0500 gross and GBP 605,068.1900 net, matching the monthly
API. The six monthly API points reconcile to the accepted range totals. An
earlier screenshot showed Jan 27, 2010 net sales of GBP 28,480.3800. The pinned
frontend production build succeeded, the local gateway was rebuilt, and
readiness returned `{"status":"ready","database":"ready"}`. Save the daily
screenshot as `evidence/pb16-tc03-sales-daily.png`; save the monthly screenshot
as `evidence/pb16-tc03-sales-trends.png`.

## TC04 — Product analytics and ranking

**PASS.** The tester's Chrome screenshots show the Product analytics page on
port 8089, the selected date range Dec 1, 2009 through May 29, 2010
(exclusive), and an empty product filter. Both ranking modes match the
read-only API's full ten-row results. Sale units begins `85123A` 27,961,
`21212` 27,370, and `37410` 25,707. Gross sales (GBP) begins `M` £105,416.68,
`85123A` £76,127.91, and `DOT` £56,550.67. Both screenshots are saved in
`evidence/` as `pb16-tc04-products-units.png` and
`pb16-tc04-products-gross.png`.

## TC05 — Country analytics

**PASS (visual review).** The tester's screenshots show the Country analytics
page on port 8089 with Dec 1, 2009 through May 29, 2010 (exclusive) selected
and no product filter. The chart and table both show net sales by recorded
customer country, with eligible-line counts in the table. The UK is first at
£3,405,154.18 across 200,973 eligible lines; EIRE and the Netherlands follow
at £163,344.09 and £113,629.36. Negative totals for Nigeria and Norway are
visible and ordered below positive totals. The live API was unavailable during
this review, so no separate API comparison was made for TC05. The screenshot
is saved in `evidence/pb16-tc05-countries.png`.

## TC06 — Cancellation analytics

**PASS (visual review).** The tester's screenshot shows Cancellation analytics
on port 8089 for Dec 1, 2009 through May 29, 2010 (exclusive), with no product
filter. It displays 142 dates with accepted rows and 37 processed-empty dates,
2,037 cancellation invoices, a cancellation magnitude of £219,109.9400, and a
signed cancellation amount of -£219,109.9400. The displayed 19.1664% invoice
share agrees with 2,037 of 10,628 eligible invoice IDs. The magnitude also
matches the previously verified Overview API value rounded to pence. The
screenshot is saved in `evidence/pb16-tc06-cancellations.png`.
