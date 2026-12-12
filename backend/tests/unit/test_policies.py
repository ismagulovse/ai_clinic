import pytest

from clinic_api.modules.scheduling.policies import InvalidPolicy, normalize_policy


def test_policy_normalization_preserves_zeroes_and_insurer_spacing():
    assert normalize_policy("oms", "0012\u00a03456", "  Страховая  компания  ") == (
        "oms",
        "00123456",
        "Страховая  компания",
    )


def test_policy_rejects_invalid_type_number_and_insurer():
    valid = ("dms", "001234", "Страховая")
    for index, replacement, field in (
        (0, "other", "policy_type"),
        (1, "  ", "policy_number"),
        (1, "12А", "policy_number"),
        (1, "١٢", "policy_number"),
        (2, "   ", "insurer_name"),
    ):
        values = list(valid)
        values[index] = replacement
        with pytest.raises(InvalidPolicy) as exc:
            normalize_policy(*values)
        assert exc.value.field == field
