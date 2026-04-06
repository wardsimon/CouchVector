from types import SimpleNamespace

from couchvector.services.application.sources import SourcesService


class FakeSession:
    def __init__(self, rows):
        self.rows = rows

    def query(self, *_cols):
        return self

    def all(self):
        return self.rows


def test_list_sources_returns_discovered_source_ids_only():
    rows = [
        SimpleNamespace(doc_metadata={"source": "blog"}),
        SimpleNamespace(doc_metadata={"source": "notes"}),
    ]
    service = SourcesService(db=FakeSession(rows), doc_model=object())

    sources = service.list_sources()
    source_ids = [s.source_id for s in sources]

    assert "blog" in source_ids
    assert "notes" in source_ids
    assert "kb" not in source_ids
    assert "portfolio" not in source_ids
