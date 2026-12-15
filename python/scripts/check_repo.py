#!/usr/bin/env python3
"""Проверка структуры, версии и базовых инвариантов публичного репозитория."""

from __future__ import annotations

import ast
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION_RE = re.compile(r'__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"')

REQUIRED_FILES = (
    "README.md",
    "README.ru.md",
    "LICENSE",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    ".gitignore",
    "pyproject.toml",
    ".github/workflows/ci.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    "python/camera_recorder/__init__.py",
    "python/models/mediapipe-selfie-segmentation.onnx",
)

GITIGNORE_PATTERNS = (
    "__pycache__/",
    ".pytest_cache/",
    "python/.blur-deps/",
    "python/.test-deps/",
    ".gigatool/",
    "/build/",
    "/dist/",
    "/build-logs/*",
)


def read_version() -> str:
    text = (ROOT / "python/camera_recorder/__init__.py").read_text(encoding="utf-8")
    match = VERSION_RE.search(text)
    if not match:
        raise ValueError("не найдена __version__ в camera_recorder/__init__.py")
    return match.group(1)


def check_version(version: str, errors: list[str]) -> None:
    expected = {
        "pyproject.toml": [f'version = "{version}"'],
        "python/scripts/build-all.sh": [f"VERSION={version}"],
        "python/scripts/build-flatpak.sh": [
            f"flatpak-{version}",
            f"camera-recorder-{version}.flatpak",
        ],
        "python/packaging/rpm/camera-recorder.spec": [f"Version:        {version}"],
        "python/packaging/deb/control": [f"Version: {version}"],
    }
    for relative, needles in expected.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f"нет файла версии: {relative}")
            continue
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                errors.append(f"{relative}: не найдено {needle!r}")

    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if "GPL-3.0-only" not in pyproject:
        errors.append("pyproject.toml: не указана лицензия GPL-3.0-only")
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    if "GNU GENERAL PUBLIC LICENSE" not in license_text or "Version 3, 29 June 2007" not in license_text:
        errors.append("LICENSE: отсутствует полный текст GPL-3.0")
    if "MIT License" in license_text.splitlines()[0]:
        errors.append("LICENSE: осталась лицензия MIT")

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in GITIGNORE_PATTERNS:
        if pattern not in gitignore:
            errors.append(f".gitignore: отсутствует шаблон {pattern!r}")


def check_model(errors: list[str]) -> None:
    models_py = (ROOT / "python/camera_recorder/effects/models.py").read_text(encoding="utf-8")
    match = re.search(r'MODEL_SHA256\s*=\s*"([0-9a-f]{64})"', models_py)
    if not match:
        errors.append("не найден MODEL_SHA256")
        return
    model = ROOT / "python/models/mediapipe-selfie-segmentation.onnx"
    if not model.is_file():
        errors.append("нет включённой модели mediapipe-selfie-segmentation.onnx")
        return
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if digest != match.group(1):
        errors.append(f"SHA-256 модели не совпадает: {digest}")


def check_python_syntax(errors: list[str]) -> None:
    roots = [
        ROOT / "python/camera_recorder",
        ROOT / "python/tests",
        ROOT / "python/research/blur",
    ]
    for base in roots:
        for path in sorted(base.rglob("*.py")):
            if any(part in {".venv", "__pycache__", ".blur-deps", ".test-deps"} for part in path.parts):
                continue
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except (SyntaxError, UnicodeDecodeError) as exc:
                errors.append(f"синтаксис {path.relative_to(ROOT)}: {exc}")


def check_private_paths(errors: list[str]) -> None:
    roots = [
        ROOT / "README.md",
        ROOT / "README.ru.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "SECURITY.md",
        ROOT / "THIRD_PARTY_NOTICES.md",
        ROOT / "python/camera_recorder",
        ROOT / "python/tests",
        ROOT / "python/docs",
        ROOT / "python/packaging",
        ROOT / "python/scripts",
    ]
    for base in roots:
        paths = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in paths:
            if path == Path(__file__).resolve() or not path.is_file():
                continue
            if path.suffix in {".png", ".jpg", ".jpeg", ".mp4", ".onnx"}:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            private_prefixes = ("/mnt" + "/files/", "/home" + "/")
            if any(prefix in text for prefix in private_prefixes):
                errors.append(f"локальный абсолютный путь в {path.relative_to(ROOT)}")


def main() -> int:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        path = ROOT / relative
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"отсутствует или пуст: {relative}")
    try:
        version = read_version()
        check_version(version, errors)
    except ValueError as exc:
        errors.append(str(exc))
        version = "unknown"
    check_model(errors)
    check_python_syntax(errors)
    check_private_paths(errors)
    if errors:
        print("Проверка репозитория не пройдена:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Структура репозитория в порядке; версия {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
