# Whence Domain Glossary (`CONTEXT.md`)

| Term | Definition |
| :--- | :--- |
| **Source** | A connected warehouse table or view (DuckDB or BigQuery) registered in Whence. |
| **Semantic Model** | A logical dataset built on top of a Source, defining its time column, grain, Dimensions, and Metrics. |
| **Dimension** | A categorical or temporal attribute used to slice, group, or filter a Metric (e.g., `region`, `plan_tier`). |
| **Metric** | A named quantitative measure defined over a Semantic Model (e.g., `revenue`, `conversion_rate`). |
| **Additive Metric** | A metric whose values can be summed across segments (e.g., `SUM(revenue)`, `COUNT(orders)`). |
| **Ratio Metric** | A metric defined as `numerator / denominator` (e.g., `revenue / orders`, `conversions / sessions`). |
| **Window** | The target time period being analysed or compared (e.g., a clicked day/week). |
| **Baseline** | The reference time period against which the target Window is compared (e.g., prior period or rolling median). |
| **Driver** | A Dimension value (segment) whose change or mix shift explains a portion of the overall Metric movement. |
| **Rate & Mix Decomposition** | Splitting a Ratio Metric's change into *rate effect* (within-segment change), *mix effect* (segment share shift), and *volume/interaction*. |
| **Evidence (`ExplainEvidence`)** | The structured, deterministic statistical output of the explain pipeline, including drivers, checks, and confidence. |
| **Confidence** | A 0–100 score and tier (`high`, `medium`, `low`) summarising sample support, noise (MAD), and data quality checks. |
