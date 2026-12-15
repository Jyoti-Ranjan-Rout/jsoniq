import json

import pytest

from formatter import InvalidOptionError, format_json, minify_json
from validator import JSONIQError

RAW = '{"b":1,"a":{"z":[1,2],"y":null}}'


def test_two_and_four_space_indent():
    assert format_json(RAW, indent=2)["output"].splitlines()[1] == '  "b": 1,'
    assert format_json(RAW, indent=4)["output"].splitlines()[1] == '    "b": 1,'


def test_tab_and_custom_indent():
    assert format_json(RAW, indent="tab")["output"].splitlines()[1].startswith("\t")
    assert format_json(RAW, indent="3")["output"].splitlines()[1].startswith("   \"")


@pytest.mark.parametrize("bad", [0, 9, -1, "abc", 2.5, None, True, [], {}])
def test_invalid_indent_rejected(bad):
    with pytest.raises(InvalidOptionError):
        format_json(RAW, indent=bad)


def test_sort_keys():
    out = format_json(RAW, sort_keys=True)["output"]
    assert out.index('"a"') < out.index('"b"')
    assert out.index('"y"') < out.index('"z"')


def test_keys_keep_order_by_default():
    out = format_json(RAW)["output"]
    assert out.index('"b"') < out.index('"a"')


def test_unicode_preserved_not_escaped():
    out = format_json('{"n": "नमस्ते 世界 \\u00e9"}')["output"]
    assert "नमस्ते 世界 é" in out and "\\u" not in out


def test_minify():
    assert minify_json('{\n "a": [1, 2],\n "b": "x y"\n}')["output"] == '{"a":[1,2],"b":"x y"}'


def test_roundtrip_is_equivalent():
    assert json.loads(format_json(RAW)["output"]) == json.loads(RAW)
    assert json.loads(minify_json(RAW)["output"]) == json.loads(RAW)


def test_empty_collections():
    assert format_json("[]")["output"] == "[]"
    assert format_json("{}")["output"] == "{}"


def test_invalid_json_raises_structured_error():
    with pytest.raises(JSONIQError) as info:
        format_json('{"a": 1,}')
    assert info.value.payload["line"] == 1


def test_scalars_are_valid_json():
    assert format_json('"hello"')["output"] == '"hello"'
    assert minify_json("42")["output"] == "42"
