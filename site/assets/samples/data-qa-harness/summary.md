# Regression summary

## Suite

| Field | Value |
| --- | --- |
| suite_id | warehouse_release |
| verdict | FAIL |
| contract_sha256 | b633362b1c1ced480b74cd872c0498af61690549768c385ba983b8bb33cf3f99 |
| baseline_sha256 | 124335cecc77dedb969f2717b0ad35e9267e88cb87486c7f6d9e973d1ba9315f |
| failed_rules | 6 |
| warn_rules | 0 |
| tables_checked | 4 |
| total_rows | 44 |

## Table drift

| Table | Status | Baseline rows | Candidate rows | Missing keys (bps) | Max null increase (bps) | Max TVD (bps) | Max median shift (bps) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| customers | evaluated | 12 | 11 | 833 | 5455 | 758 | 0 |
| orders | evaluated | 12 | 11 | 833 | 0 | 8333 | 8750 |
| order_items | evaluated | 12 | 11 | 833 | 0 | 8333 | 7778 |
| shipments | evaluated | 12 | 11 | 833 | 0 | 758 | 0 |

## Findings

| Table | Rule | Code | Columns | Severity | Count |
| --- | --- | --- | --- | --- | --- |
| orders | order_line_balance | AGGREGATE_INVARIANT_VIOLATION | warehouse, order_id, total | fail | 1 |
| customers | n/a | NULL_DRIFT_EXCEEDED | postal_code | fail | 1 |
| orders | n/a | PRIMARY_KEY_CHURN_EXCEEDED | n/a | fail | 1 |
| orders | n/a | CATEGORICAL_DRIFT_EXCEEDED | payment_channel | fail | 1 |
| orders | n/a | NUMERIC_DISTRIBUTION_DRIFT_EXCEEDED | total | fail | 1 |
| orders | n/a | NUMERIC_MEDIAN_SHIFT_EXCEEDED | total | fail | 1 |
