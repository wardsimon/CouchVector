from __future__ import annotations

from couchvector.settings import Settings, settings


def parse_source_prefix_map(raw: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for token in [part.strip() for part in raw.split(",") if part.strip()]:
        if "=" not in token:
            continue
        source_id, prefix = token.split("=", 1)
        normalized_source_id = source_id.strip()
        normalized_prefix = normalize_source_prefix(prefix)
        if normalized_source_id and normalized_prefix:
            mapping[normalized_source_id] = normalized_prefix
    return mapping


def normalize_source_prefix(value: str) -> str:
    stripped = value.strip().strip("/")
    if not stripped:
        return ""
    return f"{stripped}/"


def get_source_prefix(
    source_id: str,
    *,
    settings_obj: Settings = settings,
) -> str:
    configured = parse_source_prefix_map(settings_obj.mcp.source_prefix_map)
    if source_id in configured:
        return configured[source_id]
    return normalize_source_prefix(source_id)


def infer_source_id(
    *,
    path: str | None = None,
    external_id: str | None = None,
) -> str | None:
    candidate = (path or external_id or "").strip().lstrip("/")
    if not candidate:
        return None
    source_id = candidate.split("/", 1)[0].strip()
    return source_id or None
