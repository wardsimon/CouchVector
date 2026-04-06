import pytest

from couchvector.services.couchdb_listener import handle_change, process_change
from tests.conftest import FakeSession


class FakeSeqRepo:
    def __init__(self):
        self.updated = []

    def update_last_seq(self, seq: str):
        self.updated.append(seq)


class FakeFailureRepo:
    def __init__(self):
        self.records = []

    def record_failure(self, **kwargs):
        self.records.append(kwargs)


def test_process_change_skips_when_no_doc(caplog):
    session = FakeSession()
    process_change({"id": "1"}, session, parser=object())
    assert session.committed is False
    assert session.last_query is None


def test_process_change_deletes_when_marked_deleted():
    session = FakeSession()
    change = {"doc": {"_id": "doc-1", "deleted": True}}

    process_change(change, session, parser=object())

    assert session.last_query.filtered is not None
    assert session.committed is True


def test_process_change_skips_non_plain_type():
    session = FakeSession()
    ingest_calls = []

    process_change(
        {"doc": {"_id": "doc-2", "type": "binary"}},
        session,
        parser=object(),
        ingest_fn=lambda *args, **kwargs: ingest_calls.append(True),
    )

    assert ingest_calls == []
    assert session.committed is False


def test_process_change_skips_outside_paths():
    session = FakeSession()
    ingest_calls = []

    process_change(
        {"doc": {"_id": "doc-3", "type": "plain", "path": "other/path.md"}},
        session,
        parser=object(),
        ingest_fn=lambda *args, **kwargs: ingest_calls.append(True),
    )

    assert ingest_calls == [True]
    assert session.committed is False


def test_process_change_ingests_plain_doc():
    session = FakeSession()
    ingest_calls = []

    process_change(
        {
            "doc": {
                "_id": "notes/keep.md",
                "type": "plain",
                "path": "notes/keep.md",
            }
        },
        session,
        parser="parser",
        ingest_fn=lambda db, doc, parser: ingest_calls.append((db, doc, parser)),
    )

    assert ingest_calls == [
        (
            session,
            {"_id": "notes/keep.md", "type": "plain", "path": "notes/keep.md"},
            "parser",
        )
    ]
    assert session.committed is False


def test_process_change_processes_plain_doc_with_id_only():
    session = FakeSession()
    ingest_calls = []

    process_change(
        {
            "doc": {
                "_id": "references/item.md",
                "type": "plain",
            }
        },
        session,
        parser="parser",
        ingest_fn=lambda *_args, **_kwargs: ingest_calls.append(True),
    )

    assert ingest_calls == [True]


def test_process_change_raises_when_ingest_fails():
    session = FakeSession()

    with pytest.raises(RuntimeError):
        process_change(
            {"doc": {"_id": "notes/bad.md", "type": "plain", "path": "notes/bad.md"}},
            session,
            parser="parser",
            ingest_fn=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                RuntimeError("boom")
            ),
        )


def test_handle_change_updates_last_seq_only_after_success():
    session = FakeSession()
    seq_repo = FakeSeqRepo()
    failure_repo = FakeFailureRepo()

    ok = handle_change(
        change={
            "seq": "11-g1AAA",
            "doc": {"_id": "notes/ok.md", "type": "plain", "path": "notes/ok.md"},
        },
        db_session=session,
        parser="parser",
        seq_repo=seq_repo,
        failure_repo=failure_repo,
        consumer_name="worker-a",
        ingest_fn=lambda *_args, **_kwargs: "notes/ok",
    )

    assert ok is True
    assert seq_repo.updated == ["11-g1AAA"]
    assert failure_repo.records == []
    assert session.rolled_back is False


def test_handle_change_does_not_advance_offset_on_failure():
    session = FakeSession()
    seq_repo = FakeSeqRepo()
    failure_repo = FakeFailureRepo()

    ok = handle_change(
        change={
            "seq": "22-g1BBB",
            "id": "notes/fail.md",
            "doc": {"_id": "notes/fail.md", "type": "plain", "path": "notes/fail.md"},
        },
        db_session=session,
        parser="parser",
        seq_repo=seq_repo,
        failure_repo=failure_repo,
        consumer_name="worker-b",
        ingest_fn=lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("ingest failed")
        ),
    )

    assert ok is False
    assert seq_repo.updated == []
    assert session.rolled_back is True
    assert len(failure_repo.records) == 1
    failure = failure_repo.records[0]
    assert failure["consumer_name"] == "worker-b"
    assert failure["source_id"] == "notes"
    assert failure["external_id"] == "notes/fail.md"
    assert failure["seq"] == "22-g1BBB"
    assert failure["error_code"] == "RuntimeError"
