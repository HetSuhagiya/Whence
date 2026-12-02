"""Single source of truth for every Explain engine threshold and confidence rule.

Changing any value here changes engine behaviour. Follow the change policy in
docs/ENGINE_SPEC.md section 9 (failing case first, benchmark before/after,
baseline update, CHANGELOG entry, ENGINE_VERSION bump).
"""

from dataclasses import dataclass

# --- Versions -----------------------------------------------------------------
# ENGINE_VERSION: bump on ANY change to engine behaviour (maths, thresholds, rules).
# EVIDENCE_SCHEMA_VERSION: bump when the Evidence object shape changes.
ENGINE_VERSION = "1.1.0"
EVIDENCE_SCHEMA_VERSION = "2.1"

# --- Step 3: size and noise ---------------------------------------------------
MIN_HISTORY_FOR_NOISE = 3  # below this no median/MAD baseline can be formed
SHORT_HISTORY_PERIODS = 8  # below this confidence is capped at Medium
MAD_NORMAL_SCALE = 1.4826  # makes MAD consistent with the std-dev of a normal
Z_WHEN_MAD_ZERO_AND_CHANGED = 3.0  # flat history but current moved: treat as outside
Z_WHEN_HISTORY_INSUFFICIENT = 2.0  # placeholder z reported with insufficient history
HISTORY_RANK_FRACTION = 0.90  # change must exceed >= 90% of historical |deltas|
MAD_EPSILON = 1e-9
# Bonferroni-adjusted two-sided critical z by number of dimensions searched.
Z_CRIT_BY_DIMENSIONS: dict[int, float] = {1: 1.96, 2: 2.24, 3: 2.39, 4: 2.50}
Z_CRIT_MANY_DIMENSIONS = 2.58  # five or more dimensions

# --- Step 4: seasonality ------------------------------------------------------
SEASONALITY_EXPLAINS_SHARE = 0.75  # weekday effect share that explains the change
SEASONALITY_PATTERN_SHARE = 0.40  # weekday effect share that counts as a pattern

# --- Step 5: driver search ----------------------------------------------------
NULL_SPIKE_EXCLUDE_INCREASE = 0.15  # dimension with null share up >15pts is not blamed
OFFSETTING_GROSS_TO_NET_RATIO = 2.5  # gross movement > 2.5x net change = offsetting
OFFSETTING_SEGMENT_MIN_GROSS_SHARE = 0.05  # segment listed if > 5% of gross movement

# --- Step 6: two-way drill ----------------------------------------------------
TWO_WAY_TARGET_SHARE = 0.60  # a two-way segment must explain >= 60% of change
TWO_WAY_PROMOTE_SHARE = 0.60  # and then becomes the lead driver

# --- Step 7: data quality -----------------------------------------------------
DQ_ZERO_DROP_MIN_BASELINE_ROWS = 30
DQ_APPEARANCE_MIN_CURRENT_ROWS = 30
DQ_NULL_SPIKE_INCREASE = 0.15

# --- Broad-based decline ------------------------------------------------------
BROAD_MIN_NEGATIVE_SEGMENTS = 4
BROAD_DRIVER_MIN_LIFT = (
    1.5  # a negative segment is a driver only if its share of change >= 1.5x its share of baseline
)

# --- Step 9: confidence -------------------------------------------------------
HIGH_TOP_SHARE = 0.50  # single segment share needed for High
HIGH_DRILL_SHARE = 0.60  # two-way segment share needed for High
MEDIUM_TOP3_SHARE = 0.60  # top-3 combined share needed for Medium
MEDIUM_TOP_SHARE = 0.35  # single segment share enough for Medium

# --- Explain Detail v2 presentation (does not affect confidence) --------------
RATE_EFFECT_DOMINANT_SHARE = 0.80  # ratio metric: summed rate effect explains >= 80% of the change
RULED_OUT_SHARE = 0.15
BROAD_RISE_LIFT_MIN = 0.70
BROAD_RISE_LIFT_MAX = 1.30
TIMING_PEAK_SHARE = 0.35
MAX_DRIVERS_IN_EVIDENCE = 15
MAX_OFFSETTING_IN_EVIDENCE = 10


def z_critical(num_dimensions: int) -> float:
    """Bonferroni-adjusted critical z for the number of dimensions searched."""
    n = max(1, num_dimensions)
    return Z_CRIT_BY_DIMENSIONS.get(n, Z_CRIT_MANY_DIMENSIONS)


@dataclass(frozen=True)
class ConfidenceRule:
    """One row of the confidence decision table, evaluated in `order`."""

    rule_id: str
    order: int
    outcome: str  # Low | Medium | High
    condition: str
    inputs: tuple[str, ...]
    thresholds: str
    rationale: str
    defined_in: str = "app/explain/pipeline.py::step_compute_confidence"


CONFIDENCE_RULES: tuple[ConfidenceRule, ...] = (
    ConfidenceRule(
        "L1_incomplete",
        1,
        "Low",
        "Current period is partial or incomplete",
        ("is_complete",),
        "is_complete is False",
        "A partial period is not comparable to a full baseline.",
    ),
    ConfidenceRule(
        "L2_severe_data_quality",
        2,
        "Low",
        "Any high-severity data quality issue",
        ("dq_issues",),
        "severity == high (zero_drop, null_spike, duplicate_jump)",
        "A pipeline fault explains the movement better than any business driver.",
    ),
    ConfidenceRule(
        "L3_broad_based",
        3,
        "Low",
        "Broad-based decline, no single segment stands out",
        ("is_broad_based",),
        f"{BROAD_MIN_NEGATIVE_SEGMENTS}+ negative segments, none with lift >= {BROAD_DRIVER_MIN_LIFT}",
        "An even decline has no driver to name.",
        "app/explain/detectors/broad_based.py",
    ),
    ConfidenceRule(
        "L4_seasonality",
        4,
        "Low",
        "Routine weekday or seasonal cycle explains the change",
        ("seasonality_result",),
        f"weekday_effect_share >= {SEASONALITY_EXPLAINS_SHARE}",
        "A routine cycle is not an anomaly.",
    ),
    ConfidenceRule(
        "M2a_offsetting_outside_normal",
        5,
        "Medium",
        "Offsetting segments are unusually large although the net change is within noise",
        ("has_offsetting", "offsetting_outside_normal"),
        "largest offsetting segment robust z >= z_crit (config.Z_CRIT_BY_DIMENSIONS)",
        "A net change near zero can hide one big gain and one big loss; report them, do not dismiss as noise. Added in 1.1.0.",
        "app/explain/detectors/offsetting.py",
    ),
    ConfidenceRule(
        "L5_within_noise",
        6,
        "Low",
        "Change is inside normal historical volatility",
        ("noise_result",),
        f"z < z_crit(dimensions) or rank below {HISTORY_RANK_FRACTION:.0%} of history",
        "Normal fluctuation should not be presented as a cause.",
    ),
    ConfidenceRule(
        "L6_low_support",
        7,
        "Low",
        "Lead segment has too few rows",
        ("top_driver.low_support",),
        "max(rows_current, rows_baseline) < min_rows",
        "A tiny segment can swing wildly by chance.",
    ),
    ConfidenceRule(
        "M1_short_history",
        8,
        "Medium",
        "Fewer than 8 historical periods",
        ("noise_result.history_periods_count",),
        f"history periods < {SHORT_HISTORY_PERIODS}",
        "Normal variation cannot be judged from a short history, so High is not allowed.",
    ),
    ConfidenceRule(
        "H2_rate_effect_dominant",
        9,
        "High",
        "Ratio metric: the rate effect explains the change across segments",
        ("rate_effect_dominant", "has_offsetting"),
        f"summed rate effect share >= {RATE_EFFECT_DOMINANT_SHARE}, change outside normal range, no offsetting",
        "Rates moved inside every segment (for example prices fell everywhere); segment shares are small by construction. Added in 1.1.0.",
        "app/explain/detectors/rate_effect.py",
    ),
    ConfidenceRule(
        "H1_dominant_driver",
        10,
        "High",
        "One segment or two-way segment dominates and nothing offsets",
        ("top_driver.share_of_change", "top_drill.share_of_change", "has_offsetting"),
        f"segment share >= {HIGH_TOP_SHARE} or drill share >= {HIGH_DRILL_SHARE}, no offsetting",
        "A dominant segment on a clearly unusual, complete, well-supported change.",
    ),
    ConfidenceRule(
        "M2_offsetting",
        11,
        "Medium",
        "Large opposing movements largely cancel",
        ("has_offsetting",),
        f"gross movement > {OFFSETTING_GROSS_TO_NET_RATIO}x net change",
        "The net change hides bigger gross effects; name them but do not crown one.",
    ),
    ConfidenceRule(
        "M3_top3_or_top",
        12,
        "Medium",
        "Top three segments together explain most of the change",
        ("top_3_drivers", "top_driver.share_of_change"),
        f"top-3 share >= {MEDIUM_TOP3_SHARE} or top share >= {MEDIUM_TOP_SHARE}",
        "A concentrated but not single-source change.",
    ),
    ConfidenceRule(
        "L7_no_explanation",
        13,
        "Low",
        "Nothing explains enough of the movement",
        ("top_3_drivers",),
        "none of the rules above",
        "Default when no segment or combination is concentrated enough.",
    ),
)
