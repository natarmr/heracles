"""Registry preserves validated squat behavior and exposes explicit experimental support."""

import pytest

from repcoach.exercises import ExerciseStatus, UnknownExercise, registry, select_exercise
from repcoach.session import RepSession
from repcoach.config import Settings


def test_squat_registry_matches_legacy_defaults():
    definition = select_exercise("squat")
    assert definition.status is ExerciseStatus.VALIDATED
    assert (definition.tracked_angle, definition.down_deg, definition.up_deg) == ("knee", 125.0, 160.0)
    assert (definition.min_dwell, definition.smoothing) == (3, 0.4)
    session = RepSession(settings := Settings(), exercise="squat")
    assert session.counter.down_deg == 125.0
    assert session.counter.up_deg == 160.0


def test_unknown_exercise_lists_supported_names_and_status():
    with pytest.raises(UnknownExercise) as caught:
        registry.select("cartwheel")
    assert "squat (VALIDATED)" in str(caught.value)


def test_cli_exercise_listing(capsys):
    from main import run
    assert run(["--list-exercises"]) == 0
    assert "squat [VALIDATED]" in capsys.readouterr().out
