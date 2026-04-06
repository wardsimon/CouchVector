from importlib import import_module

__all__ = [
    "DocumentsService",
    "IngestionService",
    "RetrievalService",
    "SourcesService",
]

_EXPORT_MAP = {
    "DocumentsService": "couchvector.services.application.documents",
    "IngestionService": "couchvector.services.application.ingestion",
    "RetrievalService": "couchvector.services.application.retrieval",
    "SourcesService": "couchvector.services.application.sources",
}


def __getattr__(name):
    if name not in _EXPORT_MAP:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module = import_module(_EXPORT_MAP[name])
    value = getattr(module, name)
    globals()[name] = value
    return value
