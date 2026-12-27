from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "install.sh"
API_URL = "https://api.github.com/repos/otetswoo/camera_recorder/releases/latest"
FAKE_RPM = b"FAKE RPM\n"
FAKE_RPM_SIZE = len(FAKE_RPM)
FAKE_RPM_SHA256 = hashlib.sha256(FAKE_RPM).hexdigest()
REAL_TOOLS = (
    "python3",
    "sha256sum",
    "awk",
    "sed",
    "wc",
    "head",
    "mktemp",
    "mkdir",
    "rm",
    "tr",
    "sort",
    "cat",
)

CURL_SHIM = '''import base64
import json
import os
import sys

API_URL = "https://api.github.com/repos/otetswoo/camera_recorder/releases/latest"

args = sys.argv[1:]
url = args[-1]
output = None
mode = "get"
for index, arg in enumerate(args):
    if arg == "--output" and index + 1 < len(args):
        output = args[index + 1]
    elif arg == "--head":
        mode = "head"
    elif arg == "--range":
        mode = "range"

log_path = os.environ.get("CURL_LOG")
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"args": args, "url": url, "output": output, "mode": mode}) + "\\n")

with open(os.environ["SHIM_CURL_CONFIG"], encoding="utf-8") as fh:
    config = json.load(fh)

if url == API_URL:
    spec = config.get("api", {})
    rc = int(spec.get("rc", 0))
    if rc:
        sys.exit(rc)
    if output and output != "/dev/null":
        with open(output, "wb") as fh:
            fh.write(spec.get("body", "").encode("utf-8"))
    sys.stdout.write(str(int(spec.get("http_code", 200))))
    sys.exit(0)

spec = config.get("assets", {}).get(url)
if spec is None:
    sys.stdout.write("404")
    sys.exit(0)

if mode == "head":
    rc = int(spec.get("head_rc", 0))
    status = spec.get("head_status", spec.get("get_status", 200))
elif mode == "range":
    rc = int(spec.get("range_rc", 0))
    status = spec.get("range_status", 206)
else:
    rc = int(spec.get("get_rc", 0))
    status = spec.get("get_status", 200)

if rc:
    sys.exit(rc)

if mode == "get" and output and output != "/dev/null":
    with open(output, "wb") as fh:
        fh.write(base64.b64decode(spec.get("content_b64", "")))

sys.stdout.write(str(int(status)))
'''

RPM_SHIM = '''import os
import sys

args = sys.argv[1:]
version = os.environ.get("RPM_INSTALLED_VERSION", "")
if args and args[0] == "-q":
    if "--quiet" in args:
        sys.exit(0 if version else 1)
    if "--qf" in args:
        if version:
            sys.stdout.write(version)
            sys.exit(0)
        sys.exit(1)
sys.exit(1)
'''

APT_SHIM = '''import hashlib
import json
import os
import sys

args = sys.argv[1:]
entry = {"args": args}
if args:
    path = args[-1]
    entry["file"] = path
    entry["file_exists"] = os.path.isfile(path)
    if os.path.isfile(path):
        with open(path, "rb") as fh:
            data = fh.read()
        entry["file_size"] = len(data)
        entry["file_sha256"] = hashlib.sha256(data).hexdigest()
log_path = os.environ.get("APT_LOG")
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\\n")
sys.exit(int(os.environ.get("APT_RC", "0") or "0"))
'''

SUDO_SHIM = '''import json
import os
import sys

args = sys.argv[1:]
log_path = os.environ.get("SUDO_LOG")
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"args": args}) + "\\n")
if not args:
    sys.exit(1)
os.execvp(args[0], args)
'''

ID_SHIM = '''import os
import sys

if sys.argv[1:2] == ["-u"]:
    sys.stdout.write(os.environ.get("SHIM_UID", "1000") + "\\n")
    sys.exit(0)
sys.exit(1)
'''

UNAME_SHIM = '''import os
import sys

if "-m" in sys.argv[1:]:
    sys.stdout.write(os.environ.get("SHIM_ARCH", "x86_64") + "\\n")
    sys.exit(0)
sys.exit(1)
'''


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class Harness:
    def __init__(self, base: Path, *, sudo: bool, arch: str) -> None:
        self.base = base
        self.shim_dir = base / "bin"
        self.state_dir = base / "state"
        self.tmp_root = base / "tmp"
        for directory in (self.shim_dir, self.state_dir, self.tmp_root):
            directory.mkdir(parents=True)
        for name in REAL_TOOLS:
            real = shutil.which(name)
            assert real is not None, name
            (self.shim_dir / name).symlink_to(real)
        self._write_shim("curl", CURL_SHIM)
        self._write_shim("rpm", RPM_SHIM)
        self._write_shim("apt-get", APT_SHIM)
        self._write_shim("id", ID_SHIM)
        self._write_shim("uname", UNAME_SHIM)
        if sudo:
            self._write_shim("sudo", SUDO_SHIM)
        self.arch = arch
        self.curl_log = self.state_dir / "curl.log"
        self.apt_log = self.state_dir / "apt.log"
        self.sudo_log = self.state_dir / "sudo.log"
        self.config_path = self.state_dir / "curl-config.json"
        self.os_release = self.state_dir / "os-release"
        self.os_release.write_text(
            'NAME="ALT Workstation"\nID=altlinux\nID_LIKE="altlinux"\n',
            encoding="utf-8",
        )

    def _write_shim(self, name: str, body: str) -> None:
        path = self.shim_dir / name
        python = str(Path(shutil.which("python3") or "/usr/bin/python3"))
        path.write_text(f"#!{python}\n{body}", encoding="utf-8")
        path.chmod(0o755)

    def run(
        self,
        *args: str,
        release: dict | None = None,
        api_body: str | None = None,
        api_http_code: int = 200,
        api_rc: int = 0,
        asset_specs: dict | None = None,
        installed_version: str | None = None,
        uid: int = 1000,
        apt_rc: int = 0,
        arch: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        if api_body is None:
            api_body = json.dumps(release, ensure_ascii=False) if release is not None else "{}"
        config = {
            "api": {"rc": api_rc, "http_code": api_http_code, "body": api_body},
            "assets": asset_specs or {},
        }
        self.config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        for log in (self.curl_log, self.apt_log, self.sudo_log):
            if log.exists():
                log.unlink()
        env = {
            "PATH": str(self.shim_dir),
            "TMPDIR": str(self.tmp_root),
            "LC_ALL": "C.UTF-8",
            "LANG": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
            "SHIM_CURL_CONFIG": str(self.config_path),
            "CURL_LOG": str(self.curl_log),
            "APT_LOG": str(self.apt_log),
            "APT_RC": str(apt_rc),
            "SUDO_LOG": str(self.sudo_log),
            "SHIM_UID": str(uid),
            "SHIM_ARCH": arch or self.arch,
            "RPM_INSTALLED_VERSION": installed_version or "",
            "OS_RELEASE_FILE": str(self.os_release),
        }
        bash = shutil.which("bash") or "/bin/bash"
        return subprocess.run(
            [bash, str(SCRIPT), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=30,
            check=False,
            start_new_session=True,
        )

    def curl_calls(self) -> list[dict]:
        return _read_jsonl(self.curl_log)

    def apt_calls(self) -> list[dict]:
        return _read_jsonl(self.apt_log)

    def sudo_calls(self) -> list[dict]:
        return _read_jsonl(self.sudo_log)


@pytest.fixture
def make_harness(tmp_path: Path):
    def _make(*, sudo: bool = True, arch: str = "x86_64") -> Harness:
        return Harness(tmp_path / "harness", sudo=sudo, arch=arch)

    return _make


@pytest.fixture
def harness(make_harness) -> Harness:
    return make_harness()


def make_asset(
    name: str,
    *,
    tag: str = "v0.3.0",
    content: bytes = FAKE_RPM,
    size: int | None = None,
    get_status: int = 200,
    head_status: int = 200,
    range_status: int = 206,
    get_rc: int = 0,
    head_rc: int = 0,
    range_rc: int = 0,
) -> tuple[dict, str, dict]:
    url = (
        f"https://github.com/otetswoo/camera_recorder/releases/download/{tag}/{name}"
    )
    api_asset = {
        "name": name,
        "browser_download_url": url,
        "size": len(content) if size is None else size,
    }
    spec = {
        "content_b64": base64.b64encode(content).decode("ascii"),
        "get_status": get_status,
        "head_status": head_status,
        "range_status": range_status,
        "get_rc": get_rc,
        "head_rc": head_rc,
        "range_rc": range_rc,
    }
    return api_asset, url, spec


def make_release(tag: str, assets: list[dict], *, body: str = "") -> dict:
    return {
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "body": body,
        "assets": list(assets),
    }


def base_release(
    tag: str = "v0.3.0",
    name: str | None = None,
    *,
    include_checksum: bool = True,
    checksum_content: str | None = None,
    **asset_kwargs,
) -> tuple[dict, dict, str, str | None]:
    version = tag.lstrip("v")
    name = name or f"camera-recorder-{version}-1.x86_64.rpm"
    rpm_api, rpm_url, rpm_spec = make_asset(name, tag=tag, **asset_kwargs)
    assets = [rpm_api]
    specs = {rpm_url: rpm_spec}
    checksum_url = None
    if include_checksum:
        if checksum_content is None:
            checksum_content = f"{FAKE_RPM_SHA256}  {name}\n"
        checksum_api, checksum_url, checksum_spec = make_asset(
            "SHA256SUMS", tag=tag, content=checksum_content.encode("utf-8")
        )
        assets.append(checksum_api)
        specs[checksum_url] = checksum_spec
    return make_release(tag, assets), specs, rpm_url, checksum_url


def test_install_when_not_installed(harness: Harness):
    release, specs, rpm_url, checksum_url = base_release()
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0.3.0" in result.stdout
    assert "не установлена" in result.stdout
    apt = harness.apt_calls()
    assert len(apt) == 1
    assert apt[0]["args"][:2] == ["install", "-y"]
    assert "--" in apt[0]["args"]
    package = Path(apt[0]["args"][-1])
    assert package.name == "camera-recorder-0.3.0-1.x86_64.rpm"
    assert harness.tmp_root in package.parents
    assert ROOT not in package.parents
    assert apt[0]["file_exists"] is True
    assert apt[0]["file_size"] == FAKE_RPM_SIZE
    assert apt[0]["file_sha256"] == FAKE_RPM_SHA256
    assert list(harness.tmp_root.iterdir()) == []
    assert [call["url"] for call in harness.curl_calls()] == [
        API_URL,
        rpm_url,
        checksum_url,
    ]


def test_installed_latest_version_is_not_reinstalled(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(
        release=release, asset_specs=specs, installed_version="0.3.0"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "уже установлена" in result.stdout
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


def test_older_installed_version_is_updated(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(
        release=release, asset_specs=specs, installed_version="0.2.4"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0.2.4" in result.stdout
    assert "0.3.0" in result.stdout
    assert len(harness.apt_calls()) == 1


def test_missing_compatible_rpm_fails(harness: Harness):
    assets = []
    specs = {}
    for name in (
        "camera-recorder_0.3.0_amd64.deb",
        "camera-recorder-0.3.0.flatpak",
        "camera-recorder-0.3.0-x86_64.AppImage",
        "camera-recorder-0.3.0-1.aarch64.rpm",
    ):
        api_asset, url, spec = make_asset(name, content=b"other")
        assets.append(api_asset)
        specs[url] = spec
    release = make_release("v0.3.0", assets)
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode != 0
    assert "нет RPM для архитектуры x86_64" in result.stderr
    assert "camera-recorder-0.3.0-1.aarch64.rpm" in result.stderr
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


def test_network_error_fetching_release_fails(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(release=release, asset_specs=specs, api_rc=7)
    assert result.returncode != 0
    assert "сетевая ошибка" in result.stderr
    assert "код 7" in result.stderr
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


@pytest.mark.parametrize(
    ("api_http_code", "api_body", "expected"),
    [
        (500, "", "500"),
        (404, "", "404"),
        (200, "{не json", "некорректный JSON"),
    ],
)
def test_github_api_errors_fail(
    harness: Harness, api_http_code: int, api_body: str, expected: str
):
    release, specs, _, _ = base_release()
    result = harness.run(
        release=release,
        asset_specs=specs,
        api_http_code=api_http_code,
        api_body=api_body,
    )
    assert result.returncode != 0
    assert expected in result.stderr
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


@pytest.mark.parametrize(
    ("asset_kwargs", "expected"),
    [
        ({"get_status": 500}, "HTTP 500"),
        ({"get_rc": 28}, "сетевая ошибка"),
    ],
)
def test_package_download_error_fails_before_install(
    harness: Harness, asset_kwargs: dict, expected: str
):
    release, specs, rpm_url, _ = base_release(**asset_kwargs)
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode != 0
    assert expected in result.stderr
    assert harness.apt_calls() == []
    assert rpm_url in [call["url"] for call in harness.curl_calls()]


def test_missing_checksum_asset_warns_and_installs(harness: Harness):
    release, specs, _, checksum_url = base_release(include_checksum=False)
    assert checksum_url is None
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Предупреждение" in result.stderr
    assert "целостность пакета" in result.stderr
    assert "не проверялась" in result.stderr
    assert "SHA-256 подтверждена" not in result.stdout
    assert len(harness.apt_calls()) == 1


def test_valid_checksum_asset_is_verified(harness: Harness):
    release, specs, _, checksum_url = base_release()
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SHA-256 подтверждена по источнику: SHA256SUMS" in result.stdout
    assert "Предупреждение" not in result.stderr
    assert checksum_url in [call["url"] for call in harness.curl_calls()]
    assert len(harness.apt_calls()) == 1


def test_mismatched_checksum_aborts_before_install(harness: Harness):
    release, specs, _, _ = base_release(
        checksum_content="0" * 64 + "  camera-recorder-0.3.0-1.x86_64.rpm\n"
    )
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode != 0
    assert "не совпадает" in result.stderr
    assert harness.apt_calls() == []


def test_non_root_uses_sudo_apt(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(release=release, asset_specs=specs, uid=1000)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "sudo" in result.stdout
    sudo = harness.sudo_calls()
    assert len(sudo) == 1
    assert sudo[0]["args"][:3] == ["apt-get", "install", "-y"]
    apt = harness.apt_calls()
    assert len(apt) == 1
    assert sudo[0]["args"][-1] == apt[0]["args"][-1]


def test_root_uses_apt_without_sudo(make_harness):
    harness = make_harness()
    release, specs, _, _ = base_release()
    result = harness.run(release=release, asset_specs=specs, uid=0)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "от имени root" in result.stdout
    assert harness.sudo_calls() == []
    assert len(harness.apt_calls()) == 1


def test_missing_sudo_fails_before_install(make_harness):
    harness = make_harness(sudo=False)
    release, specs, _, _ = base_release()
    result = harness.run(release=release, asset_specs=specs, uid=1000)
    assert result.returncode != 0
    assert "не найдена необходимая утилита: sudo" in result.stderr
    assert harness.apt_calls() == []


def test_downgrade_requires_explicit_flag(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(
        release=release, asset_specs=specs, installed_version="0.4.0"
    )
    assert result.returncode != 0
    assert "новее доступной" in result.stderr
    assert "--allow-downgrade" in result.stderr
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


def test_downgrade_allowed_with_flag(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(
        "--allow-downgrade",
        release=release,
        asset_specs=specs,
        installed_version="0.4.0",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Понижение версии разрешено параметром --allow-downgrade." in result.stdout
    apt = harness.apt_calls()
    assert len(apt) == 1
    assert "-o" in apt[0]["args"]
    assert "APT::Get::allow-downgrade=true" in apt[0]["args"]


def test_help_flag(harness: Harness):
    result = harness.run("--help")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "--version" in result.stdout
    assert "--check" in result.stdout
    assert harness.curl_calls() == []
    assert harness.apt_calls() == []


def test_version_flag(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run("--version", release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == "0.3.0"
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


def test_check_reports_package_and_availability(harness: Harness):
    release, specs, rpm_url, _ = base_release()
    result = harness.run("--check", release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Последняя доступная версия: 0.3.0" in result.stdout
    assert "Подходящий пакет: camera-recorder-0.3.0-1.x86_64.rpm" in result.stdout
    assert "Пакет доступен для скачивания" in result.stdout
    assert "не установлена" in result.stdout
    assert harness.apt_calls() == []
    calls = harness.curl_calls()
    assert [call["url"] for call in calls] == [API_URL, rpm_url]
    assert calls[1]["mode"] == "head"
    assert calls[1]["output"] == "/dev/null"


def test_check_reports_installed_version_up_to_date(harness: Harness):
    release, specs, _, _ = base_release()
    result = harness.run(
        "--check",
        release=release,
        asset_specs=specs,
        installed_version="0.3.0",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Установленная версия: 0.3.0 (актуальна)." in result.stdout
    assert harness.apt_calls() == []


def test_check_falls_back_to_range_after_head_rejection(harness: Harness):
    release, specs, rpm_url, _ = base_release(head_status=405, range_status=206)
    result = harness.run("--check", release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Пакет доступен для скачивания" in result.stdout
    calls = [call for call in harness.curl_calls() if call["url"] == rpm_url]
    assert [call["mode"] for call in calls] == ["head", "range"]
    assert all(call["output"] == "/dev/null" for call in calls)


def test_check_reports_unavailable_package(harness: Harness):
    release, specs, _, _ = base_release(head_status=404, range_status=404)
    result = harness.run("--check", release=release, asset_specs=specs)
    assert result.returncode != 0
    assert "HTTP 404" in result.stderr
    assert harness.apt_calls() == []


def test_selects_rpm_matching_release_tag(harness: Harness):
    old_api, old_url, old_spec = make_asset("camera-recorder-0.2.4-1.x86_64.rpm")
    new_name = "camera-recorder-0.3.0-1.x86_64.rpm"
    new_api, new_url, new_spec = make_asset(new_name)
    checksum_api, checksum_url, checksum_spec = make_asset(
        "SHA256SUMS",
        content=f"{FAKE_RPM_SHA256}  {new_name}\n".encode("utf-8"),
    )
    release = make_release("v0.3.0", [old_api, new_api, checksum_api])
    specs = {
        old_url: old_spec,
        new_url: new_spec,
        checksum_url: checksum_spec,
    }
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    apt = harness.apt_calls()
    assert len(apt) == 1
    assert Path(apt[0]["args"][-1]).name == new_name
    curl_urls = [call["url"] for call in harness.curl_calls()]
    assert old_url not in curl_urls
    assert new_url in curl_urls


def test_ambiguous_same_version_rpms_fail(harness: Harness):
    first_api, first_url, first_spec = make_asset(
        "camera-recorder-0.3.0-1.x86_64.rpm"
    )
    second_api, second_url, second_spec = make_asset(
        "camera-recorder-0.3.0-2.x86_64.rpm"
    )
    checksum_api, checksum_url, checksum_spec = make_asset(
        "SHA256SUMS",
        content=(
            f"{FAKE_RPM_SHA256}  camera-recorder-0.3.0-1.x86_64.rpm\n"
        ).encode("utf-8"),
    )
    release = make_release(
        "v0.3.0", [first_api, second_api, checksum_api]
    )
    specs = {
        first_url: first_spec,
        second_url: second_spec,
        checksum_url: checksum_spec,
    }
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode != 0
    assert "неоднозначный выбор RPM" in result.stderr
    assert harness.apt_calls() == []
    assert [call["url"] for call in harness.curl_calls()] == [API_URL]


def test_non_rpm_assets_are_not_selected(harness: Harness):
    rpm_name = "camera-recorder-0.3.0-1.x86_64.rpm"
    assets = []
    specs = {}
    ignored_urls = []
    for name, content in (
        ("camera-recorder_0.3.0_amd64.deb", b"deb"),
        ("camera-recorder-0.3.0.flatpak", b"flatpak"),
        ("camera-recorder-0.3.0-x86_64.AppImage", b"appimage"),
        (rpm_name, FAKE_RPM),
    ):
        api_asset, url, spec = make_asset(name, content=content)
        assets.append(api_asset)
        specs[url] = spec
        if name != rpm_name:
            ignored_urls.append(url)
    checksum_api, checksum_url, checksum_spec = make_asset(
        "SHA256SUMS",
        content=f"{FAKE_RPM_SHA256}  {rpm_name}\n".encode("utf-8"),
    )
    assets.append(checksum_api)
    specs[checksum_url] = checksum_spec
    release = make_release("v0.3.0", assets)
    result = harness.run(release=release, asset_specs=specs)
    assert result.returncode == 0, result.stdout + result.stderr
    apt = harness.apt_calls()
    assert len(apt) == 1
    assert Path(apt[0]["args"][-1]).name == rpm_name
    curl_urls = [call["url"] for call in harness.curl_calls()]
    for url in ignored_urls:
        assert url not in curl_urls
