"""The bundled educational consent texts are immutable by digest."""

import pytest

from clinic_api.modules.access.consents.catalog import (
    ACT_NUMBERS,
    CATALOG,
    ConsentCatalogError,
    load_text,
)


def test_three_required_educational_acts_have_readable_digest_resources():
    assert ACT_NUMBERS == ("123/2021", "456/2022", "789/2023")
    assert tuple(item.number for item in CATALOG) == ACT_NUMBERS
    assert all(item.version == "v1" and item.required for item in CATALOG)
    for item in CATALOG:
        assert item.ref.startswith("sha256:")
        body = load_text(item.ref)
        assert "Учебный образец" in body
        assert len(body) > 100


@pytest.mark.parametrize("ref", ["../secret", "sha256:0" * 64, "sha256:nope"])
def test_unlisted_or_invalid_reference_is_rejected(ref):
    with pytest.raises(ConsentCatalogError):
        load_text(ref)
