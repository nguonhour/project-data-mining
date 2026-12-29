# PB07 DQ11 merchandise eligibility

## Decision and scope

The Product Owner accepted the PB07 infrastructure and verification evidence
and requested this correction before final PB07 acceptance. Migration 002
implements the existing DOC-04 §4.1 DQ11 requirement to exclude unresolved
non-merchandise candidates from merchandise metrics. It also preserves the
accepted signed-amount and row-ID reconciliation contract in DOC-04 §6.1.
The affected design is DOC-05 §6 and its analytical examples. The affected
work is PB07 (F11–F12), PB08 (F13 staging and publication), and downstream
merchandise measures (F14–F15). No scope, story point or calendar change is
proposed. The Product Owner formally accepted the verified correction as part
of PB07 for 5 story points.

## Implementation and migration

Staging and facts already carry the comma-separated PB06 `dq_reason` field.
Facts also carry `rule_version`. An exact `DQ11_PRODUCT_CODE_REVIEW` token
means unresolved. A null reason or an unrecognized rule version means unknown
in the absence of an explicit flag. A non-null reason from reviewed version
`pb06-v1.2.0` without that token means clear for this screen. PB08 must copy
the artifact reason text exactly, including the empty string, and carry the
actual verified rule version from its manifest. A future rule version needs
a reviewed eligibility contract before its absence of a flag can count as
clear. No inference is made from product category or code syntax in SQL.

Migration 002 adds `retail_dw.v_active_transactions` for all active committed
lines and their review status. The existing `v_active_sales` output columns are
preserved and the view supplies eligible lines for all merchandise queries,
including product units, country net sales and cancellation share in DOC-05.
Record status filters continue to distinguish sales, cancellations, adjustments
and free/zero lines. The daily view retains date coverage and returns zero
merchandise values for dates with only excluded lines. `v_dim_date` remains
the calendar dimension view. Financial reconciliation sums every accepted
staging and fact line per batch, including flagged and unknown rows. It does
not use a merchandise view.

Migration 001 and the planning companion SQL remain byte-identical. The
correction changes only view definitions and adds one view, with no table
column changes or data rewrite. See the
[execution evidence](../sprints/sprint-02/pb07-execution.md) for fresh setup,
the existing-database upgrade and tests.
