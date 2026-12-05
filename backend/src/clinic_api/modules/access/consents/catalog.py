"""Immutable bundled educational texts referenced by SHA-256."""

import re
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from importlib.resources import files


class ConsentCatalogError(Exception):
    """A published text cannot be read or does not match its reference."""


@dataclass(frozen=True)
class CatalogEntry:
    number: str
    version: str
    title: str
    effective_from: date
    required: bool
    ref: str


ACT_NUMBERS = ("123/2021", "456/2022", "789/2023")
CATALOG = (
    CatalogEntry(
        ACT_NUMBERS[0],
        "v1",
        "Положение о защите персональных данных пациентов",
        date(2026, 1, 1),
        True,
        "sha256:41549eaee9d78c6c655d886fcda5c8a1f3f8bfddd114072f64b7540f3bdd4d21",
    ),
    CatalogEntry(
        ACT_NUMBERS[1],
        "v1",
        "Регламент обработки медицинских карт",
        date(2026, 1, 1),
        True,
        "sha256:6ecd6ec6a11cb0f412c2384ced576792fa929752e5745f98685e8c50083a221b",
    ),
    CatalogEntry(
        ACT_NUMBERS[2],
        "v1",
        "Согласие на оказание медицинских услуг",
        date(2026, 1, 1),
        True,
        "sha256:102260c3b9dcbbc4eb198845f82180f058626beb8d25289337d020897755e27e",
    ),
)


def load_text(ref: str) -> str:
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", ref):
        raise ConsentCatalogError("Invalid document reference")
    digest = ref.removeprefix("sha256:")
    try:
        body = files("clinic_api.modules.access.consents.texts").joinpath(
            f"{digest}.txt"
        ).read_bytes()
        value = body.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConsentCatalogError("Document text unavailable") from exc
    if sha256(body).hexdigest() != digest:
        raise ConsentCatalogError("Document text changed")
    return value
