from validator import validate_json


def err(text):
    result = validate_json(text)
    assert result["valid"] is False
    return result["error"]


def test_valid_json_returns_stats():
    result = validate_json('{"a": [1, 2, {"b": null}], "c": "x"}')
    assert result["valid"] is True
    stats = result["stats"]
    assert (stats["objects"], stats["arrays"], stats["keys"], stats["depth"]) == (2, 1, 3, 4)


def test_empty_input():
    assert err("   \n ")["type"] == "EmptyInput"


def test_missing_comma():
    e = err('{\n  "name": "Virat"\n  "age": 19\n}')
    assert e["message"].startswith("Expecting ',' delimiter")
    assert (e["line"], e["column"]) == (3, 3)
    assert '"Virat"' in e["hint"] and "comma" in e["hint"]
    assert e["context"][-1]["error"] and e["context"][-1]["caret"] == 2


def test_missing_closing_brace():
    e = err('{\n  "name": "Virat",\n  "age": 19')
    assert e["line"] == 3
    assert "missing a closing }" in e["hint"]


def test_missing_closing_brace_with_trailing_newline_points_at_last_line():
    e = err('{\n  "a": 1\n')
    assert e["line"] == 2 and "}" in e["hint"]


def test_missing_closing_bracket_array():
    assert "closing ]" in err("[1, 2, 3")["hint"]


def test_missing_quote():
    e = err('{\n  "name: "Virat"\n}')
    assert "':' delimiter" in e["message"]
    assert "quotation" in e["hint"]


def test_trailing_comma_object_and_array():
    assert "trailing comma" in err('{"a": 1,}')["hint"]
    assert "trailing comma" in err("[1, 2,]")["hint"]


def test_single_quotes():
    assert "double quotes" in err("{'a': 1}")["hint"]


def test_unterminated_string():
    assert "not closed" in err('{"a": "abc')["hint"]


def test_control_character_in_string():
    assert "escaped" in err('"a\nb"')["hint"]


def test_extra_data():
    assert err('{"a": 1} {"b": 2}')["message"].startswith("Extra data")


def test_nan_and_infinity_are_rejected_with_location():
    e = err('{"a": NaN}')
    assert e["type"] == "NonStandardConstant" and e["line"] == 1 and e["column"] == 7
    assert validate_json('{"a": "NaN"}')["valid"] is True


def test_number_out_of_range():
    assert err('{"a": 1e999}')["type"] == "NumberOutOfRange"


def test_duplicate_keys_warn():
    result = validate_json('{"a": 1, "a": 2}')
    assert result["valid"] is True
    assert "Duplicate key" in result["warnings"][0]["message"]


def test_unicode_is_valid():
    assert validate_json('{"नाम": "世界 ✓ 😀"}')["valid"] is True


def test_very_long_line_is_windowed():
    text = "[" + ",".join(["1"] * 5000) + ",]"
    e = err(text)
    row = e["context"][-1]
    assert len(row["text"]) < 200 and row["caret"] < len(row["text"]) + 1


def test_deep_nesting_does_not_crash():
    result = validate_json("[" * 100000 + "]" * 100000)
    assert result["valid"] is False or result["valid"] is True


def test_garbage_never_crashes():
    for text in ["\x00", "}", "]]]", '{"a":', "\ufeff{}", "{" * 5, "[[[", '"\\u12"', "-", "1.", "tru"]:
        assert "valid" in validate_json(text)
