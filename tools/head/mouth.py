"""Normalized default lip shapes, fitted to the input face by Head.shape."""
import numpy as np

# Horizontal scale, upper and lower opening, corner lift and side bias.
_PROFILES = {
    "aa": (0.95, 0.34, 0.46, 0.00, 0.00),
    "ih": (1.06, 0.08, 0.21, 0.03, 0.00),
    "ou": (0.54, 0.18, 0.23, 0.00, 0.00),
    "ee": (1.13, 0.12, 0.21, 0.07, 0.00),
    "oh": (0.69, 0.27, 0.39, 0.00, 0.00),
    "w5": (1.04, 0.09, 0.20, 0.16, 0.09),
    "smile": (1.05, 0.01, 0.02, 0.18, 0.00),
    "laugh": (1.06, 0.20, 0.36, 0.23, 0.00),
    "joy": (1.05, 0.08, 0.19, 0.24, 0.00),
}


def _profile(width, upper_open, lower_open, lift, bias):
    t = np.linspace(-1.0, 1.0, 33)
    envelope = np.sqrt(np.maximum(0.0, 1.0 - t * t))
    center = -lift * t * t - bias * t
    upper = center - upper_open * envelope
    lower = center + lower_open * envelope
    opening = lower - upper
    return {
        "x": width * t,
        "up": upper,
        "lo": lower,
        "teeth": upper + opening * 0.23 * envelope,
        "tongue": lower - opening * 0.28 * envelope,
    }


MOUTH = {name: _profile(*values) for name, values in _PROFILES.items()}
