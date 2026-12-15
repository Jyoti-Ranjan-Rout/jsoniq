"""JSON validation and human-friendly error reporting.

Python's ``json`` parser is the source of truth. The fields ``type``,
``message``, ``line``, ``column`` and ``offset`` of an error come straight
from the parser and are confirmed. The ``hint`` field is a heuristic
suggestion only; the user's input is never modified.
"""
import json
import math
import re

PREVIEW_WIDTH = 100
MAX_WARNINGS = 20


class JSONIQError(Exception):
    """Raised when input cannot be processed. ``payload`` is JSON-serialisable."""

    def __init__(self, payload):
        super().__init__(payload.get("message", ""))
        self.payload = payload


class _NonStandardConstant(Exception):
    pass


class _NumberOutOfRange(Exception):
    pass


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def parse(text):
    """Parse ``text`` and return ``(value, warnings)`` or raise JSONIQError."""
    if not isinstance(text, str) or not text.strip():
        raise JSONIQError({
            "type": "EmptyInput",
            "message": "Input is empty. Paste some JSON or load the sample.",
        })

    duplicates = []

    def pairs_hook(pairs):
        result = {}
        for key, value in pairs:
            if key in result and len(duplicates) < MAX_WARNINGS:
                duplicates.append(key)
            result[key] = value
        return result

    def reject_constant(name):
        raise _NonStandardConstant(name)

    def parse_float(literal):
        number = float(literal)
        if math.isinf(number):
            raise _NumberOutOfRange(literal)
        return number

    try:
        value = json.loads(
            text,
            object_pairs_hook=pairs_hook,
            parse_constant=reject_constant,
            parse_float=parse_float,
        )
    except json.JSONDecodeError as exc:
        raise JSONIQError(_describe_decode_error(exc, text)) from None
    except _NonStandardConstant as exc:
        raise JSONIQError(_describe_constant(str(exc), text)) from None
    except _NumberOutOfRange as exc:
        raise JSONIQError({
            "type": "NumberOutOfRange",
            "message": f"The number {str(exc)[:30]} is too large to represent.",
        }) from None
    except RecursionError:
        raise JSONIQError({
            "type": "RecursionError",
            "message": "This JSON is nested too deeply to process.",
        }) from None
    except ValueError as exc:  # e.g. integers with thousands of digits
        raise JSONIQError({"type": "ValueError", "message": str(exc)}) from None

    warnings = [
        {"type": "duplicate_key",
         "message": f'Duplicate key "{key}": only the last value is kept in the output.'}
        for key in dict.fromkeys(duplicates)
    ]
    return value, warnings


def validate_json(text):
    """Return ``{"valid": True, "stats": ..., "warnings": ...}`` or ``{"valid": False, "error": ...}``."""
    try:
        value, warnings = parse(text)
    except JSONIQError as exc:
        return {"valid": False, "error": exc.payload}
    return {"valid": True, "stats": compute_stats(value, text), "warnings": warnings}


def compute_stats(value, text):
    """Count structure without recursion so deep documents cannot crash us."""
    objects = arrays = keys = depth = 0
    stack = [(value, 1)]
    while stack:
        item, level = stack.pop()
        depth = max(depth, level)
        if isinstance(item, dict):
            objects += 1
            keys += len(item)
            stack.extend((child, level + 1) for child in item.values())
        elif isinstance(item, list):
            arrays += 1
            stack.extend((child, level + 1) for child in item)
    return {
        "characters": len(text),
        "lines": text.count("\n") + 1,
        "bytes": len(text.encode("utf-8", "replace")),
        "objects": objects,
        "arrays": arrays,
        "keys": keys,
        "depth": depth,
    }


# --------------------------------------------------------------------------
# Error description
# --------------------------------------------------------------------------
def _location(text, pos):
    line = text.count("\n", 0, pos) + 1
    column = pos - (text.rfind("\n", 0, pos) + 1) + 1
    return line, column


def _scan_brackets(text):
    """String-aware scan. Returns (unclosed_openers, inside_string, mismatch)."""
    stack, in_string, escaped = [], False, False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack and stack[-1] == ("{" if ch == "}" else "["):
                stack.pop()
            else:
                return stack, in_string, True
    return stack, in_string, False


def _previous_char(text, pos):
    before = text[:pos].rstrip()
    return before[-1] if before else ""


def _previous_token(text, pos):
    """Best-effort: the value that ends just before ``pos``."""
    end = len(text[:pos].rstrip())
    if end == 0:
        return None
    if text[end - 1] == '"':
        i = end - 2
        while i >= 0:
            if text[i] == '"':
                j, slashes = i - 1, 0
                while j >= 0 and text[j] == "\\":
                    slashes += 1
                    j -= 1
                if slashes % 2 == 0:
                    token = text[i:end]
                    return token if len(token) <= 40 else token[:37] + '…"'
            i -= 1
        return None
    match = re.search(r"(-?\d[\d.eE+\-]*|true|false|null|[}\]])$", text[max(0, end - 60):end])
    return match.group(1) if match else None


def _missing_closer_hint(stack):
    closers = "".join("}" if opener == "{" else "]" for opener in reversed(stack))
    if len(stack) == 1:
        kind = "object" if stack[0] == "{" else "array"
        return f"The JSON {kind} appears to be missing a closing {closers}."
    return f"{len(stack)} brackets appear to be unclosed. Add {closers} (in this order) at the end."


def _hint(exc, text, at_end, scan):
    msg, pos = exc.msg, exc.pos
    stack, in_string, mismatch = scan
    prev = _previous_char(text, pos)
    char = text[pos:pos + 1]
    unclosed = bool(stack) and not mismatch

    if msg.startswith("Unexpected UTF-8 BOM"):
        return "The text starts with an invisible byte-order mark (BOM). Delete the first character."
    if msg.startswith("Unterminated string"):
        return "A string is not closed. Check for a missing closing quotation mark or an unescaped quote inside the string."
    if msg.startswith("Invalid control character"):
        return "Line breaks and tabs inside a string must be escaped as \\n and \\t."
    if msg.startswith("Invalid \\"):
        return "A backslash in a string must start a valid escape such as \\n, \\\" or \\\\. Write a literal backslash as \\\\."

    if msg.startswith("Expecting ',' delimiter"):
        if at_end and unclosed:
            return _missing_closer_hint(stack)
        token = _previous_token(text, pos)
        if token and token not in ("}", "]"):
            return f"A comma may be missing after the {token} value."
        return "A comma may be missing between the previous item and this one."

    if msg.startswith("Expecting property name"):
        if at_end and unclosed:
            return _missing_closer_hint(stack)
        if prev == ",":
            return "Remove the trailing comma after the last property."
        if char == "'":
            return "Property names must use double quotes, not single quotes."
        return "A property name in double quotes is expected here, for example \"name\"."

    if msg.startswith("Expecting ':' delimiter"):
        if at_end and unclosed:
            return _missing_closer_hint(stack)
        return ("A colon is missing after the property name. If the name looks cut off, "
                "check the quotation marks around it.")

    if msg.startswith("Expecting value"):
        if at_end and unclosed:
            return _missing_closer_hint(stack) + " A value is also expected before the end."
        if prev == "," and char in ("]", "}"):
            return "Remove the trailing comma after the last item."
        if char == "'":
            return "Strings must use double quotes, not single quotes."
        if char == "/":
            return "Comments are not allowed in JSON."
        word = re.match(r"[A-Za-z_]+", text[pos:pos + 40])
        if word:
            return (f"{word.group(0)} is not valid JSON. Use true, false or null in lowercase, "
                    "and put strings in double quotes.")
        return "A value (string, number, object, array, true, false or null) is expected here."

    if msg.startswith("Extra data"):
        if char in ("}", "]"):
            return "There is an extra closing bracket, or the document ended earlier than intended."
        return ("A valid JSON value ended earlier, but more text follows. "
                "Check for a missing comma or a second JSON document.")
    return None


def _context(text, line, column):
    lines = text.split("\n")
    rows = []
    for number in range(max(1, line - 2), line + 1):
        raw = lines[number - 1].rstrip("\r").replace("\t", " ")
        if number != line:
            suffix = "…" if len(raw) > PREVIEW_WIDTH else ""
            rows.append({"line": number, "text": raw[:PREVIEW_WIDTH] + suffix, "error": False})
            continue
        start = max(0, column - 1 - PREVIEW_WIDTH // 2) if len(raw) > PREVIEW_WIDTH else 0
        end = start + PREVIEW_WIDTH if len(raw) > PREVIEW_WIDTH else len(raw)
        prefix = "…" if start > 0 else ""
        suffix = "…" if end < len(raw) else ""
        rows.append({
            "line": number,
            "text": prefix + raw[start:end] + suffix,
            "error": True,
            "caret": max(0, column - 1 - start + len(prefix)),
        })
    return rows


def _describe_decode_error(exc, text):
    stripped_len = len(text.rstrip())
    at_end = exc.pos >= stripped_len
    # When the parser ran off the end, point at the last real character.
    pos = stripped_len if at_end else exc.pos
    line, column = _location(text, pos)
    return {
        "type": "JSONDecodeError",
        "message": exc.msg,
        "line": line,
        "column": column,
        "offset": pos,
        "parser": {"line": exc.lineno, "column": exc.colno, "pos": exc.pos},
        "context": _context(text, line, column),
        "hint": _hint(exc, text, at_end, _scan_brackets(text)),
    }


def _describe_constant(name, text):
    for match in re.finditer(r'"(?:[^"\\]|\\.)*"|-?Infinity|NaN', text, re.S):
        if match.group(0)[0] != '"':
            line, column = _location(text, match.start())
            return {
                "type": "NonStandardConstant",
                "message": f"{name} is not valid JSON",
                "line": line,
                "column": column,
                "offset": match.start(),
                "context": _context(text, line, column),
                "hint": "NaN and Infinity are not part of the JSON standard. Use null or a string instead.",
            }
    return {"type": "NonStandardConstant", "message": f"{name} is not valid JSON"}
