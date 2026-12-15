from __future__ import annotations

import pytest

from camera_recorder.audio.recording import db_to_amplitude


def test_silence_is_zero():
    assert db_to_amplitude(-60) == 0
    assert db_to_amplitude(-80) == 0


def test_half_amplitude_is_minus_six_db():
    assert db_to_amplitude(-6.0206) == pytest.approx(0.5, abs=0.01)


def test_clipping_is_capped():
    assert db_to_amplitude(1.0) == 1.0
    assert db_to_amplitude(20.0) == 1.0
