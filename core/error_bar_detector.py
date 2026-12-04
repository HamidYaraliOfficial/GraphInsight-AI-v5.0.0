"""Error-bar detection wrapper. Error type (SD/SE/CI) is never assumed: it is stored as
'unspecified' unless the user sets it explicitly."""
from core.curve_digitizer import detect_error_bars  # noqa: F401

ERROR_TYPES = ["unspecified", "SD", "SE", "CI95", "min-max", "custom"]
