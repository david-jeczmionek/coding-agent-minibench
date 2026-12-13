from minibench.extract import extract_code


def test_single_fence():
    code, how = extract_code("Here you go:\n```python\ndef f(x):\n    return x\n```\nDone.", ["f"])
    assert code == "def f(x):\n    return x\n" and how == "fence"


def test_prefers_last_block_that_defines_entry_point():
    reply = ("```python\ndef f(x):\n    return 1\n```\nUsage:\n```python\nprint(f(2))\n```\n"
             "Better:\n```python\ndef f(x):\n    return 2\n```")
    code, how = extract_code(reply, ["f"])
    assert "return 2" in code and how == "fence"


def test_test_block_is_not_taken_as_solution():
    reply = "```python\nclass Q:\n    pass\n```\n```python\nfrom solution import Q\ndef test_q():\n    assert Q()\n```"
    code, _ = extract_code(reply, ["Q"])
    assert code.startswith("class Q")


def test_joins_blocks_when_entry_points_are_split():
    reply = "```python\ndef a():\n    return 1\n```\n```python\ndef b():\n    return a()\n```"
    code, how = extract_code(reply, ["a", "b"])
    assert how == "fence" or ("def a" in code and "def b" in code)
    code, how = extract_code("```python\nimport re\n```\n```py\ndef g():\n    return 1\n```", ["g", "h"])
    assert how == "joined" and "import re" in code and "def g" in code


def test_untagged_fence_and_raw_code():
    assert extract_code("```\ndef f():\n    return 1\n```", ["f"])[1] == "fence"
    code, how = extract_code("def f():\n    return 1", ["f"])
    assert how == "raw" and "def f" in code


def test_prose_only_gives_none():
    assert extract_code("I cannot solve this.", ["f"]) == ("", "none")


def test_truncated_reply_inside_open_fence():
    code, how = extract_code("```python\ndef f(x):\n    return [x,", ["f"])
    assert how == "fence" and code.startswith("def f")


def test_non_python_fences_ignored():
    code, how = extract_code("```bash\npip install x\n```\n```python\ndef f():\n    pass\n```", ["f"])
    assert "pip" not in code and how == "fence"


def test_assignment_counts_as_definition():
    code, how = extract_code("```python\nf = lambda x: x\n```", ["f"])
    assert how == "fence"


def test_complete_solution_detection():
    from minibench.extract import has_complete_solution
    assert not has_complete_solution("```python\ndef f():\n    return 1\n", ["f"])  # fence still open
    assert has_complete_solution("```python\ndef f():\n    return 1\n```", ["f"])
    assert not has_complete_solution("```python\nimport re\n```", ["f"])
    assert not has_complete_solution("```bash\ndef f\n```", ["f"])


def test_streaming_client_stops_after_code_block():
    import json as _json

    import httpx

    from minibench.client import ChatClient
    from minibench.extract import has_complete_solution
    pieces = ["```python\n", "def f():\n", "    return 1\n", "```", "\nThis function", " returns one."]
    body = "".join(f"data: {_json.dumps({'choices': [{'delta': {'content': p}, 'finish_reason': None}]})}\n\n"
                   for p in pieces) + "data: [DONE]\n\n"
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=body.encode(),
                                                                    headers={"content-type": "text/event-stream"}))
    client = ChatClient("http://test", transport=transport)
    out = client.complete([], temperature=0, seed=1, stop_when=lambda t: has_complete_solution(t, ["f"]))
    assert out["finish_reason"] == "stopped_by_client" and out["completion_tokens"] == 4
    assert "This function" not in out["text"]
    full = client.complete([], temperature=0, seed=1, stop_when=lambda t: False)
    assert full["text"].endswith("returns one.") and full["completion_tokens"] == 6
