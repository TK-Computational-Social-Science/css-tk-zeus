from zeus.parsing import extract_json, parse_answer

OPTS = ["a lot", "somewhat", "a little", "not at all"]


def test_answer_number_forms():
    assert parse_answer("2", OPTS) == 2
    assert parse_answer(" 3.\n", OPTS) == 3
    assert parse_answer('{"answer": 4}', OPTS) == 4
    assert parse_answer("<think>maybe 1 or 2</think>2", OPTS) == 2
    assert parse_answer("Somewhat", OPTS) == 2


def test_answer_never_guesses():
    assert parse_answer("1 or 2", OPTS) is None
    assert parse_answer("7", OPTS) is None
    assert parse_answer('{"answer": 9}', OPTS) is None
    assert parse_answer("", OPTS) is None
    assert parse_answer(None, OPTS) is None
    assert parse_answer("2.5", OPTS) is None


def test_extract_json():
    assert extract_json('Here:\n```json\n{"a": "x } y", "b": {"c": 1}}\n```') == {"a": "x } y", "b": {"c": 1}}
    assert extract_json("no json") is None
    assert extract_json('{bad} then {"ok": true}') == {"ok": True}
