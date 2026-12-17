"""Detector: offsetting_outside_normal.

Spec: offsetting effects (gross movement far larger than the net change) are only worth a
Medium confidence when the offsetting segments themselves moved by more than normal
period-to-period volatility. The largest offsetting segment movement is compared with the
history of net changes using the same robust z and Bonferroni critical value as the noise
check. A net change that is inside the noise range but hides one large gain and one large
loss is therefore reported (Medium, rule M2a) instead of being dismissed as noise (L5).
Added in v1.1.0.
"""

from app.explain.config import MAD_EPSILON, MAD_NORMAL_SCALE, MIN_HISTORY_FOR_NOISE, z_critical
from app.explain.models import DriverContribution, NoiseCheckResult


def detect_offsetting_outside_normal(
    offsetting: list[DriverContribution],
    noise_result: NoiseCheckResult,
    num_dimensions: int,
) -> bool:
    if not offsetting or noise_result.history_periods_count < MIN_HISTORY_FOR_NOISE:
        return False
    if noise_result.mad_delta <= MAD_EPSILON:
        return False
    largest = max(abs(c.contribution_amount) for c in offsetting)
    z = abs(largest - noise_result.median_delta) / (MAD_NORMAL_SCALE * noise_result.mad_delta)
    return z >= z_critical(num_dimensions)
