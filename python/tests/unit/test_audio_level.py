from __future__ import annotations

import math

import pytest

from camera_recorder.audio.recording import db_to_amplitude, peaks_to_amplitude


def test_silence_is_zero():
    assert db_to_amplitude(-60) == 0
    assert db_to_amplitude(-80) == 0
    assert db_to_amplitude(-350) == 0


def test_half_amplitude_is_minus_six_db():
    assert db_to_amplitude(-6.0206) == pytest.approx(0.5, abs=0.01)


def test_clipping_is_capped():
    assert db_to_amplitude(1.0) == 1.0
    assert db_to_amplitude(20.0) == 1.0
    assert db_to_amplitude(math.inf) == 1.0


def test_non_finite_and_invalid_values_are_silence():
    assert db_to_amplitude(math.nan) == 0.0
    assert db_to_amplitude(-math.inf) == 0.0
    assert db_to_amplitude(None) == 0.0  # type: ignore[arg-type]
    assert db_to_amplitude("abc") == 0.0  # type: ignore[arg-type]


def test_peaks_to_amplitude_uses_loudest_channel():
    assert peaks_to_amplitude([math.nan, -6.0206]) == pytest.approx(0.5, abs=0.01)
    assert peaks_to_amplitude(-6.0206) == pytest.approx(0.5, abs=0.01)


def test_peaks_to_amplitude_lost_signal_is_silence():
    assert peaks_to_amplitude([]) == 0.0
    assert peaks_to_amplitude(None) == 0.0
    assert peaks_to_amplitude([math.nan, math.nan]) == 0.0
    assert peaks_to_amplitude([-math.inf, -math.inf]) == 0.0
    assert peaks_to_amplitude(["-", None]) == 0.0
    assert peaks_to_amplitude([-70.0, -350.0]) == 0.0
