# Whence Explain Engine: Specification (engine v1.0.0)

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
Schema version 2.0.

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
| broad_based | `broad_based.py` | forces Low (L3) |
| two_way | `two_way.py` | promotes lead driver, can give High (H1) |

Each module's docstring is its one-paragraph spec; tests are in `tests/test_detectors.py`.

## 7. Confidence rule table (evaluated in this order; defined in `config.CONFIDENCE_RULES`)

| Order | Rule | Outcome | Condition | Thresholds | Defined in |
|---|---|---|---|---|---|
| 1 | L1_incomplete | Low | current period partial | `is_complete` false | `pipeline.step_compute_confidence` |
| 2 | L2_severe_data_quality | Low | any high-severity DQ issue | zero_drop, null_spike, duplicate_jump | same |
| 3 | L3_broad_based | Low | broad decline | 4+ negative segments, each share < 0.38 | `detectors/broad_based.py` |
| 4 | L4_seasonality | Low | routine cycle explains change | weekday share >= 0.75 | same as 1 |
| 5 | L5_within_noise | Low | change within normal volatility | z < z_crit or rank < 90% of history | same |
| 6 | L6_low_support | Low | lead segment too small | rows < `min_rows` | same |
| 7 | M1_short_history | Medium | fewer than 8 history periods | < 8 | same |
| 8 | H1_dominant_driver | High | one segment or two-way segment dominates, nothing offsets | share >= 0.50, or drill >= 0.60 | same |
| 9 | M2_offsetting | Medium | opposing movements cancel | gross > 2.5x net | same |
| 10 | M3_top3_or_top | Medium | top 3 together explain most | top-3 >= 0.60 or top >= 0.35 | same |
| 11 | L7_no_explanation | Low | none of the above | | same |

Rationale per rule is in `config.py`. `tests/test_detectors.py::test_every_confidence_rule_outcome_is_reachable` exercises each.

## 8. Known limitations (as of 1.0.0)

- **N6 broad decline**: 11 of 12 fresh-seed runs are Low, one returned Medium naming Google Organic (wrong Medium). Target T8 not met.
- **Under-confidence**: discount day (S3), price fall (S6) and offsetting (S12) scenarios return Low although their scenario files
  expect High or Medium. This is safe (no wrong High) but means Medium has almost no support in the benchmark (n=1).
- The hit definition for rate and mix scenarios (`rate_effect`, `mix_effect`) accepts "dominates", not "dominates and has the
  expected sign". The N3 scorer should require mix dominant and rate negative (open item from the close-out list).
- At Low confidence ranked movers are still returned (`no_driver_lists_nothing` is informational, not a target).
- Feedback exports from a thumbs-down are unlabelled until the analyst supplies the right answer; stored Evidence cannot be re-run
  because inputs are not stored.
- Synthetic scenarios are written by the same author as the engine; the real-data golden set (`eval/golden/`) is the independent check
  and is still unlabelled for Olist.

## 9. Targets and benchmark

Run `make engine-bench`. 19 scenarios x 12 sealed release seeds (`eval/seeds.json`, release set "1.0.0") = 228 runs,
through `build_explain_inputs`. Wilson 95% intervals. `docs/engine_baseline.json` is the saved baseline;
`make engine-check` (part of `make check`) fails if any metric or per-scenario result gets worse.

| Id | Target | Today (228 runs) | Status |
|---|---|---|---|
| T1 | Wrong High: 0 across >= 200 runs, upper 95% bound <= 1.9% | 0/228, upper 1.66% | MET |
| T2 | Noise false alarms <= 2% | 0/12 | MET |
| T3 | Top-1 >= 95% for planted effects >= 20% | 108/108 | MET |
| T4 | Top-3 >= 95% for planted effects >= 10% | 120/120 | MET |
| T5 | Controls correctly declined 100% | 24/24 | MET |
| T6 | High confidence right >= 99% | 84/84 | MET |
| T7 | Medium confidence right >= 90% | 0/1 (the one Medium was a wrong N6 result) | NOT MET (n too small, and the single case is wrong) |
| T8 | Broad decline declined (Low) >= 95% | 11/12 = 91.7% | NOT MET |

Latency of `run_from_data`: p50 about 0.18 ms, p95 about 0.2 ms (recorded, not gated: machine dependent).

Seed policy: dev seeds `[42, 101, 2024]` are for tuning. Legacy test seeds and the close-out seeds are retired from tuning.
The release set is generated once per release with `random.Random("whence-engine-<version>-release-seeds")`, never used for
tuning, and replaced (not reused) at the next release.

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
