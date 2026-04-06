from importlib import import_module

__all__ = [
    "DocumentsService",
    "IngestionService",
    "QAService",
    "RetrievalService",
    "SourcesService",
    "image_service",
]

_EXPORT_MAP = {
    "image_service": "couchvector.services.image_service",
    "QAService": "couchvector.services.qa_service",
    "RetrievalService": "couchvector.services.application.retrieval",
    "DocumentsService": "couchvector.services.application.documents",
    "SourcesService": "couchvector.services.application.sources",
    "IngestionService": "couchvector.services.application.ingestion",
}


def __getattr__(name):
    if name not in _EXPORT_MAP:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module = import_module(_EXPORT_MAP[name])
    value = module if name == "image_service" else getattr(module, name)
    globals()[name] = value
    return value
