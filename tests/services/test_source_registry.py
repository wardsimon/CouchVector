from couchvector.services.source_registry import (
    get_source_prefix,
    infer_source_id,
    parse_source_prefix_map,
)
from couchvector.settings import Settings


def test_parse_source_prefix_map_normalizes_entries():
    result = parse_source_prefix_map("notes=notes,guides=guides/, invalid")

    assert result == {"notes": "notes/", "guides": "guides/"}


def test_get_source_prefix_uses_configured_mapping():
    custom_settings = Settings(SOURCE_PREFIX_MAP="notes=docs/notes")

    assert get_source_prefix("notes", settings_obj=custom_settings) == "docs/notes/"
    assert get_source_prefix("guides", settings_obj=custom_settings) == "guides/"


def test_infer_source_id_uses_first_path_segment():
    assert infer_source_id(path="notes/intro.md") == "notes"
    assert infer_source_id(external_id="guides/install.md") == "guides"
    assert infer_source_id(path="") is None
