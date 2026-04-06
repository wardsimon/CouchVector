from couchvector.models.ingestion_failure import IngestionFailure
from couchvector.repos.ingestion_failure_repo import IngestionFailureRepo
from tests.conftest import FakeSession


def test_record_failure_persists_row():
    session = FakeSession()
    repo = IngestionFailureRepo(session)

    row = repo.record_failure(
        consumer_name="worker-1",
        source_id="blog",
        external_id="blog/one.md",
        seq="11-abc",
        error_code="RuntimeError",
        error_message="boom",
        payload={"id": "blog/one.md"},
    )

    assert isinstance(row, IngestionFailure)
    assert session.committed is True
    assert len(session.added) == 1
    assert session.added[0].consumer_name == "worker-1"
    assert session.added[0].error_message == "boom"
