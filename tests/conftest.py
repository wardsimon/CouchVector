import pycouchdb


class FakeCouchDB:
    """
    Minimal in-memory CouchDB stand-in.
    Set track_calls=True to record the order of get() calls.
    """

    def __init__(self, docs: dict, track_calls: bool = False):
        self.docs = docs
        self.track_calls = track_calls
        self.calls = []

    def get(self, doc_id: str) -> dict:
        if self.track_calls:
            self.calls.append(doc_id)
        if doc_id not in self.docs:
            raise pycouchdb.exceptions.NotFound(doc_id)
        return self.docs[doc_id]

    def all(self, include_docs: bool = True):
        if self.track_calls:
            self.calls.append(f"all(include_docs={include_docs})")
        if include_docs:
            return [{"doc": doc} for doc in self.docs.values()]
        return list(self.docs.values())


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value


class FakeQuery:
    def __init__(self, rows, first_result=None):
        self.rows = rows
        self.filtered = None
        self.first_result = first_result
        self.order_expr = None
        self.limit_value = None

    def filter(self, expr):
        self.filtered = expr
        return self

    def order_by(self, expr):
        self.order_expr = expr
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def all(self):
        if self.limit_value is None:
            return self.rows
        return self.rows[: self.limit_value]

    def first(self):
        if self.first_result is not None:
            return self.first_result
        return self.rows[0] if self.rows else None

    def delete(self, synchronize_session=None):
        # returns 0 deletions by default
        return 0


class FakeSession:
    """
    Lightweight SQLAlchemy Session stand-in for PostViewService tests.
    """

    def __init__(self, rows=None, record_map=None, execute_value=1, first_result=None):
        self.rows = rows or []
        self.record_map = record_map or {}
        self.execute_value = execute_value
        self.first_result = first_result
        self.executed_stmt = None
        self.committed = False
        self.last_query = None
        self.offset = None
        self.added = []
        self.queried_model = None
        self.rolled_back = False

    def query(self, *cols):
        if cols:
            self.queried_model = cols[0]
        self.last_query = FakeQuery(self.rows, first_result=self.first_result)
        return self.last_query

    def get(self, model, key):
        return self.record_map.get(key)

    def execute(self, stmt):
        from tests.conftest import (  # local import to avoid circular on import
            FakeResult,
        )

        self.executed_stmt = stmt
        return FakeResult(self.execute_value)

    def add(self, obj):
        self.added.append(obj)
        self.offset = obj

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True
