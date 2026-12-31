"""Providers must receive the conversation exactly as the client sent it."""

HISTORY = [
    {"role": "system", "content": "Be brief."},
    {"role": "user", "content": "My name is Sam"},
    {"role": "assistant", "content": "Hi Sam"},
    {"role": "user", "content": "What is my name?"},
]
EXPECTED = [(message["role"], message["content"]) for message in HISTORY]


def _complete(rig, messages, **extra):
    return rig.client.post("/v1/chat/completions", headers=rig.headers, json={"messages": messages, **extra})


def test_completion_sends_whole_conversation_in_order(rig):
    assert _complete(rig, HISTORY).status_code == 200
    assert rig.provider.conversations == [EXPECTED]


def test_streaming_sends_whole_conversation_in_order(rig):
    assert _complete(rig, HISTORY, stream=True).status_code == 200
    assert rig.provider.conversations == [EXPECTED]


def test_system_only_request_does_not_invent_an_empty_user_message(rig):
    assert _complete(rig, [{"role": "system", "content": "Say hi"}]).status_code == 200
    assert rig.provider.conversations == [[("system", "Say hi")]]


def test_cache_separates_conversations_that_differ_only_in_replies(rig):
    other = [dict(message) for message in HISTORY]
    other[2]["content"] = "Hello, whoever you are"
    first = _complete(rig, HISTORY).json()["choices"][0]["message"]["content"]
    second = _complete(rig, other).json()["choices"][0]["message"]["content"]
    repeat = _complete(rig, HISTORY).json()["choices"][0]["message"]["content"]
    assert (first, second, repeat) == ("reply 1", "reply 2", "reply 1")


def test_auto_routing_looks_at_the_latest_user_message(rig, monkeypatch):
    seen, classify = [], rig.gateway.classifier.classify
    monkeypatch.setattr(rig.gateway.classifier, "classify", lambda text: seen.append(text) or classify(text))
    _complete(rig, HISTORY)
    assert seen == ["What is my name?"]
