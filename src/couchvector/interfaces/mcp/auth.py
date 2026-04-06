from dataclasses import dataclass, field

from couchvector.settings import settings


@dataclass
class ServerContext:
    environment: str
    default_limit: int = 10
    max_limit: int = 50


@dataclass
class CallerScope:
    caller_id: str
    allowed_sources: set[str] = field(default_factory=set)
    can_reingest: bool = False
    can_update_content: bool = False


def resolve_caller_scope(caller_id: str | None = None) -> CallerScope:
    allowed_sources = parse_csv_values(settings.mcp.allowed_sources)
    return CallerScope(
        caller_id=caller_id or settings.mcp.default_caller_id,
        allowed_sources=set(allowed_sources),
        can_reingest=settings.mcp.can_reingest,
        can_update_content=settings.mcp.can_update_content,
    )


def enforce_source_scope(
    scope: CallerScope,
    requested_sources: list[str] | None,
) -> list[str] | None:
    if requested_sources is None:
        return sorted(scope.allowed_sources) if scope.allowed_sources else None

    requested_set = set(requested_sources)
    if scope.allowed_sources and not requested_set.issubset(scope.allowed_sources):
        disallowed = sorted(requested_set - scope.allowed_sources)
        raise PermissionError(f"Caller is not allowed to access sources: {disallowed}")
    return requested_sources


def parse_csv_values(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]
