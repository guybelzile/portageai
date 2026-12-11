from datetime import datetime
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from portageai.organisation import Organisation, User
from portageai.session import Session, StepTokenUsage, _step_token_usage, _token_count


class TestSession:
    def test_uid_is_generated_for_each_instance(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")
        first = Session(organisation=organisation, user=user)
        second = Session(organisation=organisation, user=user)

        assert isinstance(first.uid, UUID)
        assert isinstance(second.uid, UUID)
        assert first.uid != second.uid

    def test_session_contains_organisation_user_and_token_usage(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")
        usage = {
            "step": 1,
            "input_tokens": 10,
            "output_tokens": 4,
            "total_tokens": 14,
        }

        session = Session(
            organisation=organisation,
            user=user,
            tokens_usage=[usage],
        )

        assert isinstance(session.uid, UUID)
        assert session.organisation == organisation
        assert session.user == user
        assert session.tokens_usage == [StepTokenUsage(**usage)]
        assert isinstance(session.tokens_usage[0], StepTokenUsage)
        assert isinstance(session.created_at, datetime)

    def test_nested_models_are_validated_from_mappings(self):
        session = Session(
            organisation={"name": "Example", "namespace_dsn": "example.com"},
            user={"email": "user@example.com"},
        )

        assert isinstance(session.organisation, Organisation)
        assert isinstance(session.user, User)

    def test_session_explicit_values_are_preserved(self):
        uid = uuid4()
        created_at = datetime(2024, 1, 2, 3, 4, 5)

        session = Session(
            uid=uid,
            organisation=Organisation(name="Example", namespace_dsn="example.com"),
            user=User(email="user@example.com"),
            created_at=created_at,
        )

        assert session.uid == uid
        assert session.created_at == created_at
        assert session.tokens_usage == []

    def test_default_token_usage_is_independent_between_sessions(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")
        first = Session(organisation=organisation, user=user)
        second = Session(organisation=organisation, user=user)

        first.tokens_usage.append(
            {
                "step": 1,
                "input_tokens": 2,
                "output_tokens": 3,
                "total_tokens": 5,
            }
        )

        assert second.tokens_usage == []

    def test_created_at_is_generated(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")
        before_creation = datetime.now()

        session = Session(organisation=organisation, user=user)

        after_creation = datetime.now()
        assert before_creation <= session.created_at <= after_creation

    @pytest.mark.parametrize("field", ["organisation", "user"])
    def test_session_required_fields_are_rejected(self, field):
        values = {
            "organisation": Organisation(name="Example", namespace_dsn="example.com"),
            "user": User(email="user@example.com"),
        }
        values.pop(field)

        with pytest.raises(ValidationError) as exc_info:
            Session(**values)

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == (field,)

    def test_invalid_uid_is_rejected(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")

        with pytest.raises(ValidationError) as exc_info:
            Session(uid="not-a-uuid", organisation=organisation, user=user)

        assert exc_info.value.errors()[0]["loc"] == ("uid",)

    def test_invalid_token_usage_is_rejected(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")
        user = User(email="user@example.com")

        with pytest.raises(ValidationError) as exc_info:
            Session(
                organisation=organisation,
                user=user,
                tokens_usage=[
                    {
                        "step": 1,
                        "input_tokens": "not-a-token-count",
                        "output_tokens": 4,
                        "total_tokens": 5,
                    }
                ],
            )

        assert exc_info.value.errors()[0]["loc"] == (
            "tokens_usage",
            0,
            "input_tokens",
        )


class TestStepTokenUsage:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (12, 12),
            (0, 0),
            (-1, None),
            (True, None),
            ("12", None),
            (None, None),
        ],
    )
    def test_token_count(self, value, expected):
        assert _token_count(value) == expected

    @pytest.mark.parametrize("data", [{}, {"usage": None}, {"usage": []}])
    def test_missing_or_invalid_usage_returns_empty_step_usage(self, data):
        assert _step_token_usage(data, "nvidia", 3) == StepTokenUsage(
            step=3,
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
        )

    def test_openai_compatible_usage_is_normalized(self):
        assert _step_token_usage(
            {
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 4,
                    "total_tokens": 14,
                }
            },
            "nvidia",
            2,
        ) == StepTokenUsage(
            step=2,
            input_tokens=10,
            output_tokens=4,
            total_tokens=14,
        )

    def test_total_is_calculated_when_provider_does_not_return_it(self):
        assert _step_token_usage(
            {"usage": {"prompt_tokens": 10, "completion_tokens": 4}},
            "nvidia",
            2,
        ) == StepTokenUsage(
            step=2,
            input_tokens=10,
            output_tokens=4,
            total_tokens=14,
        )

    @pytest.mark.parametrize(
        ("usage", "expected_input", "expected_output"),
        [
            ({"prompt_tokens": -1, "completion_tokens": 4}, None, 4),
            ({"prompt_tokens": 10, "completion_tokens": -1}, 10, None),
            ({"prompt_tokens": 10}, 10, None),
        ],
    )
    def test_total_is_unknown_when_a_token_count_is_invalid_or_missing(
        self, usage, expected_input, expected_output
    ):
        assert _step_token_usage({"usage": usage}, "nvidia", 2) == StepTokenUsage(
            step=2,
            input_tokens=expected_input,
            output_tokens=expected_output,
            total_tokens=None,
        )

    def test_provider_total_is_preserved(self):
        assert _step_token_usage(
            {
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 4,
                    "total_tokens": 99,
                }
            },
            "nvidia",
            2,
        ) == StepTokenUsage(
            step=2,
            input_tokens=10,
            output_tokens=4,
            total_tokens=99,
        )

    def test_anthropic_usage_includes_cache_tokens(self):
        assert _step_token_usage(
            {
                "usage": {
                    "input_tokens": 10,
                    "cache_read_input_tokens": 3,
                    "cache_creation_input_tokens": 2,
                    "output_tokens": 5,
                }
            },
            "anthropic",
            1,
        ) == StepTokenUsage(
            step=1,
            input_tokens=15,
            output_tokens=5,
            total_tokens=20,
            cache_read_input_tokens=3,
            cache_creation_input_tokens=2,
        )

    def test_anthropic_usage_defaults_missing_cache_counts_to_zero(self):
        assert _step_token_usage(
            {"usage": {"input_tokens": 10, "output_tokens": 5}},
            "anthropic",
            1,
        ) == StepTokenUsage(
            step=1,
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
        )

    def test_anthropic_input_is_unknown_when_a_cache_count_is_invalid(self):
        assert _step_token_usage(
            {
                "usage": {
                    "input_tokens": 10,
                    "cache_read_input_tokens": -1,
                    "output_tokens": 5,
                }
            },
            "anthropic",
            1,
        ) == StepTokenUsage(
            step=1,
            input_tokens=None,
            output_tokens=5,
            total_tokens=None,
            cache_read_input_tokens=None,
            cache_creation_input_tokens=0,
        )

