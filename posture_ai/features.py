"""Stable, versioned features derived from reliable pose landmarks."""
from math import hypot, isfinite
from .engine import Point, measure

SCHEMA_VERSION = 1
FEATURE_NAMES = (
    "neck_ratio", "head_offset", "ear_span_ratio",
    "shoulder_tilt", "ear_tilt", "relative_head_depth",
)


def validate_features(values):
    try:
        values = tuple(float(v) for v in values)
    except (TypeError, ValueError):
        return None
    if len(values) != len(FEATURE_NAMES) or not all(map(isfinite, values)):
        return None
    if values[0] <= 0 or values[2] < 0:
        return None
    return values


def extract_features(points, depths, width, height):
    """Order: left ear, right ear, left shoulder, right shoulder.

    Depth is MediaPipe's estimated z coordinate, not a measured distance.
    Normalize geometry by pixel shoulder span, including z (x-scale units).
    """
    if len(points) != 4 or len(depths) != 4:
        return None
    metric = measure(*points, width, height)
    if metric is None or not all(map(isfinite, depths)):
        return None
    le, re, ls, rs = ((p.x * width, p.y * height) for p in points)
    span = hypot(ls[0] - rs[0], ls[1] - rs[1])
    return validate_features((
        metric.ratio,
        (metric.ear_center[0] - metric.shoulder_center[0]) / span,
        hypot(le[0] - re[0], le[1] - re[1]) / span,
        (rs[1] - ls[1]) / span,
        (re[1] - le[1]) / span,
        ((depths[0] + depths[1] - depths[2] - depths[3]) / 2) * width / span,
    ))
