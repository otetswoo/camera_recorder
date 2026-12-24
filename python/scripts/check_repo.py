#!/usr/bin/env python3
"""Проверка структуры, версии и базовых инвариантов публичного репозитория."""

from __future__ import annotations

import ast
import hashlib
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION_RE = re.compile(r'__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"')
APP_ID_RE = re.compile(r'APP_ID\s*=\s*"([^"]+)"')
EXPECTED_APP_ID = "io.github.otetswoo.camerarecorder"
LEGACY_APP_ID = "org.camera_recorder." + "CameraRecorder"
PROJECT_URL = "https://github.com/otetswoo/camera_recorder"

REQUIRED_FILES = (
    "README.md",
    "README.ru.md",
    "install.sh",
    ".gitattributes",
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
    "python/data/io.github.otetswoo.camerarecorder.desktop",
    "python/data/io.github.otetswoo.camerarecorder.metainfo.xml",
    "python/data/icons/hicolor/scalable/apps/io.github.otetswoo.camerarecorder.svg",
    "python/data/icons/hicolor/256x256/apps/io.github.otetswoo.camerarecorder.png",
    "python/data/icons/hicolor/symbolic/apps/io.github.otetswoo.camerarecorder-symbolic.svg",
    "python/packaging/flatpak/io.github.otetswoo.camerarecorder.yaml",
)

GITIGNORE_PATTERNS = (
    "__pycache__/",
    ".pytest_cache/",
    "python/.blur-deps/",
    "python/.test-deps/",
    ".gigatool/",
    "/build/",
    "/dist/",
    "build-logs/",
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


def check_app_integration(errors: list[str]) -> None:
    init_text = (ROOT / "python/camera_recorder/__init__.py").read_text(encoding="utf-8")
    match = APP_ID_RE.search(init_text)
    app_id = match.group(1) if match else ""
    if app_id != EXPECTED_APP_ID:
        errors.append(f"APP_ID должен быть {EXPECTED_APP_ID}, найден {app_id!r}")
    if app_id != app_id.lower():
        errors.append("APP_ID должен быть в нижнем регистре")
    desktop = ROOT / f"python/data/{EXPECTED_APP_ID}.desktop"
    if desktop.is_file():
        fields = dict(
            line.split("=", 1)
            for line in desktop.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("[") and "=" in line
        )
        if fields.get("Icon") != EXPECTED_APP_ID:
            errors.append("desktop: Icon не совпадает с Application ID")
        if fields.get("Type") != "Application" or fields.get("Terminal") != "false":
            errors.append("desktop: неверные Type/Terminal")
        if fields.get("DBusActivatable") == "true":
            errors.append("desktop: DBusActivatable=true без реализации D-Bus activation")
        if fields.get("StartupWMClass") != EXPECTED_APP_ID:
            errors.append("desktop: StartupWMClass не совпадает с измеренным WM_CLASS")
        if not fields.get("Exec") or not fields.get("Categories"):
            errors.append("desktop: отсутствует Exec или Categories")
        if shutil.which("desktop-file-validate"):
            result = subprocess.run(
                ["desktop-file-validate", str(desktop)],
                capture_output=True, text=True, check=False,
            )
            if result.returncode != 0:
                errors.append("desktop-file-validate: " + (result.stdout + result.stderr).strip())
    metainfo = ROOT / f"python/data/{EXPECTED_APP_ID}.metainfo.xml"
    if metainfo.is_file():
        try:
            root = ET.parse(metainfo).getroot()
            if root.findtext("id") != EXPECTED_APP_ID:
                errors.append("metainfo: id не совпадает с Application ID")
            launchable = root.find("launchable")
            if launchable is None or launchable.text != f"{EXPECTED_APP_ID}.desktop":
                errors.append("metainfo: launchable не указывает на desktop-файл")
            if root.findtext("project_license") is None:
                errors.append("metainfo: отсутствует project_license")
            homepage = root.find("url[@type='homepage']")
            if homepage is None or homepage.text != PROJECT_URL:
                errors.append("metainfo: homepage не совпадает с PROJECT_URL")
        except ET.ParseError as exc:
            errors.append(f"metainfo: ошибка XML: {exc}")
        if shutil.which("appstreamcli"):
            result = subprocess.run(
                ["appstreamcli", "validate", "--explain", "--no-net", str(metainfo)],
                capture_output=True, text=True, check=False,
            )
            if result.returncode != 0:
                errors.append("appstreamcli: " + (result.stdout + result.stderr).strip())
    spec_path = ROOT / "python/packaging/rpm/camera-recorder.spec"
    if spec_path.is_file():
        spec_text = spec_path.read_text(encoding="utf-8")
        if "gtk4-update-icon-cache" not in spec_text or "--include-image-data" not in spec_text:
            errors.append("RPM spec: кэш иконок не обновляется штатной командой ALT")
        if "Release:        alt1" not in spec_text:
            errors.append("RPM spec: ожидается Release alt1")
    icons = ROOT / "python/data/icons/hicolor"
    for relative in (
        f"scalable/apps/{EXPECTED_APP_ID}.svg",
        f"256x256/apps/{EXPECTED_APP_ID}.png",
        f"symbolic/apps/{EXPECTED_APP_ID}-symbolic.svg",
    ):
        path = icons / relative
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"нет иконки: hicolor/{relative}")
    if (ROOT / "python/camera_recorder/ui/stream_info.py").exists():
        errors.append("осталось отдельное окно stream_info.py")
    excluded = {".git", "build", "build-logs", "dist", ".venv", ".test-deps", "__pycache__", ".pytest_cache", ".blur-deps", ".gigatool"}
    migration_files = {
        ROOT / "python/scripts/build-all.sh",
        ROOT / "python/packaging/rpm/camera-recorder.spec",
    }
    for entry in ("README.md", "CHANGELOG.md", "THIRD_PARTY_NOTICES.md",
                  "pyproject.toml", ".github", "python"):
        base = ROOT / entry
        files = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in files:
            if not path.is_file() or path in migration_files:
                continue
            if any(part in excluded for part in path.parts):
                continue
            if path.suffix in {".png", ".jpg", ".onnx", ".pyc"}:
                continue
            if path == Path(__file__).resolve():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if LEGACY_APP_ID in text:
                errors.append(f"старый Application ID в активном файле: {path.relative_to(ROOT)}")



README_DOCS = (
    "docs/install.md",
    "docs/usage.md",
    "docs/building.md",
    "docs/troubleshooting.md",
    "docs/ru/install.md",
    "docs/ru/usage.md",
    "docs/ru/building.md",
    "docs/ru/troubleshooting.md",
)

README_HEADINGS_EN = (
    "## Download",
    "## What it can do",
    "## Screenshots",
    "## Documentation",
    "## Contributing & thanks",
    "## License",
)

README_HEADINGS_RU = (
    "## Скачать",
    "## Что умеет",
    "## Скриншоты",
    "## Документация",
    "## Участие и благодарности",
    "## Лицензия",
)

LINK_RE = re.compile(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"')


def check_relative_links(path: Path, errors: list[str]) -> None:
    text = path.read_text(encoding="utf-8")
    base = path.parent
    for match in LINK_RE.finditer(text):
        url = match.group(1) or match.group(2)
        if not url or url.startswith(("http://", "https://", "#", "mailto:")):
            continue
        target = url.split("#", 1)[0]
        if not target:
            continue
        if not (base / target).resolve().exists():
            errors.append(f"{path.relative_to(ROOT)}: битая ссылка {url}")


def check_readme(errors: list[str]) -> None:
    readme_en = ROOT / "README.md"
    readme_ru = ROOT / "README.ru.md"
    docs = [ROOT / relative for relative in README_DOCS]
    for path in (readme_en, readme_ru, *docs):
        if not path.is_file():
            errors.append(f"отсутствует файл документации: {path.relative_to(ROOT)}")
    if not readme_en.is_file() or not readme_ru.is_file():
        return
    en_text = readme_en.read_text(encoding="utf-8")
    ru_text = readme_ru.read_text(encoding="utf-8")
    for heading in README_HEADINGS_EN:
        if heading not in en_text:
            errors.append(f"README.md: отсутствует раздел {heading!r}")
    for heading in README_HEADINGS_RU:
        if heading not in ru_text:
            errors.append(f"README.ru.md: отсутствует раздел {heading!r}")
    if "README.ru.md" not in en_text:
        errors.append("README.md: нет ссылки на русскую версию README.ru.md")
    if "README.md" not in ru_text:
        errors.append("README.ru.md: нет ссылки на английскую версию README.md")
    for path in (readme_en, readme_ru, *docs):
        if path.is_file():
            check_relative_links(path, errors)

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
    check_app_integration(errors)
    check_readme(errors)
    if errors:
        print("Проверка репозитория не пройдена:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Структура репозитория в порядке; версия {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
