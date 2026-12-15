"""JSON pretty-printing and minification built on Python's ``json`` module."""
import json

from validator import JSONIQError, compute_stats, parse

MIN_INDENT, MAX_INDENT = 1, 8


class InvalidOptionError(ValueError):
    """Raised for bad formatting options (maps to HTTP 400)."""


def normalize_indent(indent):
    """Return an int (1-8) or "\\t" for tabs; reject anything else."""
    if indent in ("tab", "\t"):
        return "\t"
    if isinstance(indent, bool) or not isinstance(indent, (int, str)):
        raise InvalidOptionError("Indent must be a number from 1 to 8, or \"tab\".")
    try:
        number = int(indent)
    except ValueError:
        raise InvalidOptionError("Indent must be a number from 1 to 8, or \"tab\".") from None
    if not MIN_INDENT <= number <= MAX_INDENT:
        raise InvalidOptionError(f"Indent must be between {MIN_INDENT} and {MAX_INDENT}.")
    return number


def _dumps(value, **options):
    try:
        # ensure_ascii=False keeps Unicode readable; allow_nan=False guarantees valid JSON.
        return json.dumps(value, ensure_ascii=False, allow_nan=False, **options)
    except RecursionError:
        raise JSONIQError({
            "type": "RecursionError",
            "message": "This JSON is nested too deeply to format.",
        }) from None


def format_json(text, indent=2, sort_keys=False):
    indent_value = normalize_indent(indent)
    value, warnings = parse(text)
    output = _dumps(value, indent=indent_value, sort_keys=bool(sort_keys))
    return {"output": output, "stats": compute_stats(value, text), "warnings": warnings}


def minify_json(text, sort_keys=False):
    value, warnings = parse(text)
    output = _dumps(value, separators=(",", ":"), sort_keys=bool(sort_keys))
    return {"output": output, "stats": compute_stats(value, text), "warnings": warnings}
