from types import SimpleNamespace

from couchvector.services.application.documents import DocumentsService


class FakeColumn:
    def __eq__(self, _other):
        return self


class FakeDocModel:
    document_id = FakeColumn()


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows

    def filter(self, _expr):
        return self

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, rows):
        self.rows = rows

    def query(self, *_cols):
        return FakeQuery(self.rows)


def test_get_document_joins_chunk_content_in_order():
    rows = [
        SimpleNamespace(
            document_id="blog/post.md",
            slug="blog/post",
            title="Post",
            content="second",
            doc_metadata={"source": "blog", "order": 2},
        ),
        SimpleNamespace(
            document_id="blog/post.md",
            slug="blog/post",
            title="Post",
            content="first",
            doc_metadata={"source": "blog", "order": 1},
        ),
    ]
    service = DocumentsService(db=FakeSession(rows), doc_model=FakeDocModel)

    doc = service.get_document("blog/post.md")

    assert doc is not None
    assert doc.external_id == "blog/post.md"
    assert doc.content == "first\n\nsecond"
    assert doc.source_id == "blog"


def test_get_document_returns_none_when_missing():
    service = DocumentsService(db=FakeSession([]), doc_model=FakeDocModel)
    assert service.get_document("missing") is None


def test_get_document_inferrs_source_from_prefix_without_special_cases():
    rows = [
        SimpleNamespace(
            document_id="guide/intro.md",
            slug="guide/intro",
            title="Guide Intro",
            content="content",
            doc_metadata={},
        )
    ]
    service = DocumentsService(db=FakeSession(rows), doc_model=FakeDocModel)

    doc = service.get_document("guide/intro.md")

    assert doc is not None
    assert doc.source_id == "guide"
