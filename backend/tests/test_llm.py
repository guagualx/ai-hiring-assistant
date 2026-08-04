import pytest
import httpx
from fastapi import HTTPException

import app.services.llm as llm_module
from app.services.llm import LLMProvider, LLMResponseError, require_llm_configured


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content):
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content):
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    def __init__(self, contents):
        self.contents = list(contents)

    def create(self, **kwargs):
        return _FakeResponse(self.contents.pop(0))


class _FakeChat:
    def __init__(self, contents):
        self.completions = _FakeCompletions(contents)


class _FakeOpenAI:
    def __init__(self, contents=None, **kwargs):
        self.chat = _FakeChat(contents or ["{}"])


def test_parse_json_handles_markdown_fences():
    assert LLMProvider._parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert LLMProvider._parse_json('{"a": 1}') == {"a": 1}


def test_chat_json_retries_once_on_invalid_json(monkeypatch):
    monkeypatch.setattr(llm_module, "OpenAI", lambda **kw: _FakeOpenAI(["not json", '{"ok": true}']))
    provider = LLMProvider(api_key="k", base_url="http://x", model="m")
    assert provider.chat_json("system", "user") == {"ok": True}


def test_chat_json_fails_after_all_retries(monkeypatch):
    monkeypatch.setattr(llm_module, "OpenAI", lambda **kw: _FakeOpenAI(["bad", "worse"]))
    provider = LLMProvider(api_key="k", base_url="http://x", model="m")
    with pytest.raises(LLMResponseError):
        provider.chat_json("system", "user")


def test_chat_json_retries_transient_network_error(monkeypatch):
    class _FlakyClient:
        def __init__(self):
            self.failed = False
            self.chat = self
            self.completions = self

        def create(self, **kwargs):
            if not self.failed:
                self.failed = True
                raise httpx.ConnectError("connection reset")
            return _FakeResponse('{"ok": true}')

    monkeypatch.setattr(llm_module, "OpenAI", lambda **kw: _FlakyClient())
    provider = LLMProvider(api_key="k", base_url="http://x", model="m")
    assert provider.chat_json("system", "user") == {"ok": True}


def test_require_llm_configured_raises_503(monkeypatch):
    monkeypatch.setattr(llm_module.settings, "llm_api_key", "")
    with pytest.raises(HTTPException) as exc_info:
        require_llm_configured()
    assert exc_info.value.status_code == 503
