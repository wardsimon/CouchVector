from types import SimpleNamespace

from couchvector.services import text_embedder


def test_embed_text_uses_openai_base_url(monkeypatch):
    captured: dict[str, object] = {}

    class FakeOpenAI:
        def __init__(self, *, api_key=None, base_url=None):
            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.embeddings = SimpleNamespace(
                create=lambda **_kwargs: SimpleNamespace(
                    data=[SimpleNamespace(embedding=[0.1, 0.2])]
                )
            )

    monkeypatch.setattr(text_embedder, "OpenAI", FakeOpenAI)
    monkeypatch.setattr(text_embedder.settings, "OPENAI_API_KEY", "token")
    monkeypatch.setattr(
        text_embedder.settings,
        "OPENAI_BASE_URL",
        "https://llm.example.com/v1",
    )

    result = text_embedder.embed_text("hello")

    assert result == [0.1, 0.2]
    assert captured == {
        "api_key": "token",
        "base_url": "https://llm.example.com/v1",
    }
