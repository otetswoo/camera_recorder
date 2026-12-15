from __future__ import annotations

import pytest

from camera_recorder import diagnostics


@pytest.mark.integration
def test_self_test_records_test_source(tmp_path):
    result = diagnostics.self_test(seconds=2, test_source=True, output_dir=tmp_path)
    assert result == 0
    files = list(tmp_path.glob("*.mp4"))
    assert files, "self-test не создал MP4"
    assert files[0].stat().st_size > 1024
