from __future__ import annotations

from camera_recorder.utils.paths import default_output_dir, human_bytes, part_path_for, unique_path


def test_unique_path_avoids_overwrite(tmp_path):
    first = tmp_path / "record.mp4"
    first.write_bytes(b"x")
    second = unique_path(tmp_path, "record.mp4")
    assert second != first
    assert second.name == "record-2.mp4"


def test_part_path_is_hidden(tmp_path):
    assert part_path_for(tmp_path / "a.mp4").name == "a.mp4.part"


def test_human_bytes():
    assert human_bytes(512) == "512 Б"
    assert "КиБ" in human_bytes(2048)


def test_default_output_dir_prefers_xdg_videos(monkeypatch, tmp_path):
    videos = tmp_path / "Видео"
    videos.mkdir()
    monkeypatch.setenv("XDG_VIDEOS_DIR", str(videos))
    assert default_output_dir() == videos


def test_default_output_dir_ignores_home_as_videos(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_VIDEOS_DIR", raising=False)
    # xdg-user-dir в этом окружении может вернуть домашний каталог;
    # в таком случае используется обычный поиск Videos/Видео.
    result = default_output_dir()
    assert result == tmp_path
