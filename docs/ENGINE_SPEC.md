# Whence Explain Engine: Specification (engine v1.1.0)

Source of truth for what the engine promises. Code: `backend/app/explain/`. Every threshold and
confidence rule lives in `backend/app/explain/config.py`. Evidence carries `engine_version`
and `evidence_schema_version`.

## 1. Purpose

Given a metric, a current window and a baseline window, report **what moved and where**, how
unusual the move is, and how much to trust the attribution. Deterministic: no LLM, no web imports
(enforced by `test_layer_boundaries.py`).

## 2. What it does and does not claim

- It reports segments whose movement accounts for most of the change, ranked by contribution.
- It does **not** claim a proven cause. Confidence describes how concentrated and how unusual the
  movement is, and whether the data can be trusted, never why it happened.
- At **Low** confidence the engine still lists ranked movers (`drivers`); Low means "do not present
  these as a cause". The narrative layer must honour this. Not yet enforced by a test (see section 8).

## 3. Inputs

`build_explain_inputs(...)` in `explain/inputs.py` is the single builder used by the dashboard
(`stream_explain`), the benchmark and the golden runner. Fields: metric name and type
(additive or ratio), grain, baseline and current windows and values, `dimension_data`
(per-dimension segment values and row counts, or num/den for ratios), `history_deltas`
(8 to 26 prior period changes), `is_partial`, `weekday_effect_share`, `two_way_data`,
`dimension_summaries` (null shares, duplicate-load marker), `min_rows`.

## 4. Output: the Evidence object (`explain/models.py`)

Key fields: `engine_version`, `evidence_schema_version`, windows and values, `delta`,
`percent_change`, `drivers`, `offsetting_effects`, `top_drill`, `checks_run`, `noise_check`,
`seasonality_check`, `data_quality_issues`, `confidence` (High|Medium|Low), `confidence_reason`,
`is_complete`, plus Explain Detail v2 presentation fields (`dimension_waterfalls`,
`dimension_shares`, `segment_lift`, `timing_strip`, `segment_comparison_table`,
`ratio_decomposition`, `ruled_out_dimensions`, `confidence_breakdown`, `next_inquiries`).
Schema version 2.1 (adds `is_broad_based`).

## 5. Pipeline (10 steps)

1. **Resolve**: record metric, grain, windows.
2. **Completeness** (detector `partial_period`): a partial current window is not comparable.
3. **Size and noise**: median/MAD of the last 8 to 26 deltas; robust z with 1.4826 scale; the change
   must exceed a Bonferroni-adjusted critical z (1.96, 2.24, 2.39, 2.50, 2.58 for 1, 2, 3, 4, 5+
   dimensions) and, with at least 8 periods of history, exceed 90% of historical absolute deltas.
4. **Seasonality**: a weekday effect share of at least 0.75 explains the change; at least 0.40 is a pattern.
5. **Driver search**: additive contributions (current minus baseline per segment) or the exact
   two-point rate/mix decomposition for ratios (rate + mix sums to the total change with zero residual).
   Dimensions whose NULL share rose by more than 15 points are excluded. Offsetting effects are flagged when
   gross movement exceeds 2.5x the net change.
6. **Two-way drill** (detector `two_way`): a pair of dimensions whose combination explains at least 60% of the
   change (with enough rows) is reported and promoted to lead driver.
7. **Data-quality scan** (detectors `zero_drop`, `new_segment`, `null_spike`, `duplicate_jump`). A duplicate load
   clears drivers; a null spike with no usable lead clears drivers.
8. **Context events**: overlapping business events are attached.
9. **Confidence**: the rule table below, first match wins. Detector `broad_based` feeds rule L3.
10. **Assemble** Evidence.

## 6. Detectors (`explain/detectors/`, registry in `detectors/__init__.py`)

| Detector | Module | Effect |
|---|---|---|
| partial_period | `partial_period.py` | forces Low (L1) |
| zero_drop | `zero_drop.py` | high severity, forces Low (L2) |
| new_segment | `new_segment.py` | medium severity, informational |
| null_spike | `null_spike.py` | excludes the dimension; high severity, forces Low (L2) |
| duplicate_jump | `duplicate_jump.py` | high severity, forces Low (L2) |
| broad_based | `broad_based.py` | forces Low (L3); lift rule since 1.1.0 |
| offsetting_outside_normal | `offsetting.py` | Medium instead of Low when offsetting segments are unusually large (M2a), 1.1.0 |
| rate_effect_dominant | `rate_effect.py` | ratio metrics: suppresses broad-based, can give High (H2), 1.1.0 |
| two_way | `two_way.py` | promotes lead driver, can give High (H1) |

Each module's docstring is its one-paragraph spec; tests are in `tests/test_detectors.py`.

## 7. Confidence rule table (first match wins; defined in `config.CONFIDENCE_RULES`)

| Order | Rule | Outcome | Condition | Thresholds |
|---|---|---|---|---|
| 1 | L1_incomplete | Low | current period partial | `is_complete` false |
| 2 | L2_severe_data_quality | Low | any high-severity DQ issue | zero_drop, null_spike, duplicate_jump |
| 3 | L3_broad_based | Low | broad decline | total < 0, 4+ negative segments, none with lift >= 1.5; suppressed when the rate effect dominates a ratio metric |
| 4 | L4_seasonality | Low | routine cycle explains change | weekday share >= 0.75 |
| 5 | M2a_offsetting_outside_normal | Medium | offsetting segments unusually large although net change is within noise | largest offsetting segment robust z >= z_crit |
| 6 | L5_within_noise | Low | change within normal volatility | z < z_crit or rank < 90% of history |
| 7 | L6_low_support | Low | lead segment too small | rows < `min_rows` |
| 8 | M1_short_history | Medium | fewer than 8 history periods | < 8 |
| 9 | H2_rate_effect_dominant | High | ratio metric, rate effect explains the change, no offsetting | summed rate effect share >= 0.80 |
| 10 | H1_dominant_driver | High | one segment or two-way segment dominates, nothing offsets | share >= 0.50, or drill >= 0.60 |
| 11 | M2_offsetting | Medium | opposing movements cancel | gross > 2.5x net |
| 12 | M3_top3_or_top | Medium | top 3 together explain most | top-3 >= 0.60 or top >= 0.35 |
| 13 | L7_no_explanation | Low | none of the above | |

Rationale per rule is in `config.py`. `tests/test_detectors.py` exercises each outcome.

### Broad decline (T8 definition)
A broad decline is handled correctly only if ALL hold: confidence is Low; the evidence is flagged `is_broad_based`; no segment is
called "the driver" in the headline, summary or narrative (the fallback narrative names none at Low); any listing is labelled
"Largest movers, not causes" with each segment's lift next to it. The bench scores the first two; the last two are narrative/UI
items (see limitations).

## 8. Known limitations (as of 1.1.0)

- **Dashboard path gaps** (`tests/test_dashboard_engine_parity.py`, strict xfails): the product never passes `is_partial` or
  `weekday_effect_share` (partial-period and weekday-seasonality checks do not run), uses `min_rows=10` where the benchmark uses 20,
  and cannot detect a duplicate load that is not an exact 2.0x daily duplicate (+14.3% is indistinguishable from growth).
  Ratio metrics are not parity-tested: the dashboard passes values and row counts where the engine needs numerators and denominators.
- **T1 not met**: 3 of 1277 runs are High with the correct driver on N1 (a 10% category fall) where the scenario file expects Low
  (seeds 2024, 7777, 591558). Expected answers were not edited; a decision is needed whether High is acceptable at a 10% effect.
- **NumberChecker** tolerance is 2% relative or 1.5 absolute, not rounding at the displayed precision, and invented segment names are
  not checked (strict xfails in `tests/test_number_checker_named.py`).
- "Largest movers, not causes" labelling and lift display in the Explain dialog are not implemented yet.
- At Low confidence ranked movers are still returned (`no_driver_lists_nothing` is informational).
- Rate/mix scenario hits use "dominates", not "dominates and has the expected sign" (N3 scorer).
- Synthetic scenarios share the engine author's blind spots; the golden set (`eval/golden/`) is the independent check and the Olist cases are still unlabelled.
- Hit rate is 100% even at a 5% planted effect because the generator has no per-segment noise; the High-confidence rate is what
  separates effect sizes (for example category drop: 40% High at 5%, 100% at 10% and above).

## 9. Targets and benchmark

`make engine-bench`: 1277 runs through `build_explain_inputs` with Wilson 95% intervals: release set (19 scenarios x 12 sealed seeds,
228), extra dev (80) and fresh (120) seeds for the broad-decline, ratio and offsetting cases, legacy eval seeds (209), the 200-seed
noise sweep x 2 control scenarios (400) and the 240-run effect-size sweep. Calibration (T1, T6, T7) uses the union.
`docs/engine_baseline.json` is the baseline; `make engine-check` (part of `make check`) fails if any metric or per-scenario result
gets worse. A target with fewer than 30 runs is reported "not evaluable".

| Id | Target | Today (1.1.0) | Status | 1.0.0 before |
|---|---|---|---|---|
| T1 | zero wrong High, upper 95% bound <= 1.9% | 3/1277, upper 0.7% | NOT MET | 3/1068 (N1 only) |
| T2 | noise false alarms <= 2% | 0/223, upper 1.7% | MET | 0/212 |
| T3 | top-1 >= 95% for effects >= 20% | 477/477 | MET | 378/378 |
| T4 | top-3 >= 95% for effects >= 10% | 560/560 | MET | 450/450 |
| T5 | controls declined 100% | 446/446 | MET | 424/424 |
| T6 | High right >= 99% | 468/471 = 99.4% | MET | 179/182 |
| T7 | Medium right >= 90% | 73/73 | MET | 0/19, 19 wrong (all N6) |
| T8 | broad decline Low and flagged >= 95% | 73/73 | MET | 43/62 = 69.3% |

Latency of `run_from_data` p50 0.2 ms. End to end (`python -m eval.e2e_latency`, `stream_explain` including warehouse queries and
its built-in 0.29 s of UI pacing sleeps): DuckDB 200k rows about 0.38 s; mocked BigQuery 2.2 s at 300 ms/query and 6.5 s at
1000 ms/query. The 6 queries run sequentially.

Seed policy: dev seeds (`[42, 101, 2024]` and the `*_dev` extras) may be used for tuning; the release set, `*_fresh` extras and the
close-out seeds are never tuned on. Thresholds for 1.1.0 (lift 1.5, rate share 0.80, offsetting z_crit) were set a priori and not
tuned.

## 10. Change policy

An engine change (maths, thresholds, rules, detectors) is allowed only if **all** hold:

1. It starts from a failing case: a new benchmark scenario in `eval/scenarios/` or a golden case in `eval/golden/`, added first
   and shown failing.
2. The PR shows `make engine-bench` before and after.
3. `docs/engine_baseline.json` is updated (`python -m eval.bench --update-baseline`) and no metric gets worse without an explicit written reason.
4. `CHANGELOG.md` has an entry and `ENGINE_VERSION` in `config.py` is bumped (patch for threshold or rule fixes, minor for new detectors,
   major for Evidence-breaking changes; bump `EVIDENCE_SCHEMA_VERSION` when the shape changes).
5. A fresh release seed set is added when a release is cut; seeds in use for tuning are never used for reporting.

No threshold changes "because it feels better". Refactors that must not change behaviour keep the baseline identical.

## 11. Feedback loop

The Explain dialog has Right/Wrong plus an optional note. It stores the full Evidence snapshot, verdict and note in the local
`explain_feedback` table (`POST /api/v1/explain-feedback`). Export to golden files with
`PYTHONPATH=backend .venv/bin/python3 -m app.feedback.export`. Every wrong verdict is a new case to label, then a new test.
