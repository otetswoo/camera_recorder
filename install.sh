#!/usr/bin/env bash
# Установщик и обновлятор Camera Recorder для ALT Linux (GitHub Releases + apt-get).

set -u

PROJECT_URL="https://github.com/otetswoo/camera_recorder"
RELEASE_API_URL="https://api.github.com/repos/otetswoo/camera_recorder/releases/latest"
PACKAGE_NAME="camera-recorder"
PACKAGE_FORMAT="rpm"
APP_ID="io.github.otetswoo.camerarecorder"
LEGACY_APP_ID="org.camera_recorder.CameraRecorder"
SUPPORTED_ARCHES="x86_64 aarch64"
OS_RELEASE_FILE="${OS_RELEASE_FILE:-/etc/os-release}"

MODE="install"
ALLOW_DOWNGRADE=0
TMP_DIR=""
RELEASE_TAG=""
VERSION=""
UNAME_ARCH=""
SELECTED_NAME=""
SELECTED_URL=""
SELECTED_SIZE="0"

ASSET_NAMES=()
ASSET_URLS=()
ASSET_SIZES=()

log() {
    printf '%s\n' "$*"
}

warn() {
    printf 'Предупреждение: %s\n' "$*" >&2
}

die() {
    printf 'Ошибка: %s\n' "$*" >&2
    exit 1
}

cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf -- "$TMP_DIR"
    fi
}

trap cleanup EXIT HUP INT TERM

usage() {
    cat <<'EOF'
Camera Recorder — установка и обновление из GitHub Releases на ALT Linux.

Использование:
  install.sh [параметры]

Параметры:
  --help, -h          показать эту справку
  --version, -V       показать последнюю доступную версию Camera Recorder
  --check             проверить систему, наличие подходящего RPM и его доступность,
                      ничего не устанавливая
  --appimage          установить/обновить AppImage в домашний каталог пользователя
                      без root и создать ярлык в меню приложений и иконки hicolor
  --allow-downgrade   разрешить установку более старой версии поверх более новой
                      (явное подтверждение понижения версии)

Без параметров скрипт устанавливает Camera Recorder или обновляет уже установленную
версию до последнего опубликованного GitHub Release. Установка выполняется через apt-get
командой `apt-get install -y /путь/к/пакету.rpm`; при необходимости используется sudo.
При явно разрешённом понижении версии добавляется опция
`-o APT::Get::allow-downgrade=true`.

Пример через одну команду:
  curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash

Требования:
  ALT Linux, архитектура x86_64 или aarch64 (при наличии RPM в релизе),
  утилиты curl, python3, sha256sum, mktemp, rpm, apt-get.
EOF
}

parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --help|-h)
                MODE="help"
                ;;
            --version|-V)
                MODE="version"
                ;;
            --check)
                MODE="check"
                ;;
            --appimage)
                PACKAGE_FORMAT="appimage"
                ;;
            --allow-downgrade)
                ALLOW_DOWNGRADE=1
                ;;
            --)
                shift
                if [ $# -gt 0 ]; then
                    die "лишний аргумент: $1 (используйте --help)"
                fi
                break
                ;;
            -*)
                die "неизвестный параметр: $1 (используйте --help)"
                ;;
            *)
                die "лишний аргумент: $1 (используйте --help)"
                ;;
        esac
        shift
    done
}

require_command() {
    command -v "$1" >/dev/null 2>&1 || die "не найдена необходимая утилита: $1"
}

os_release_value() {
    local key="$1"
    local value
    value=$(sed -n "s/^${key}=//p" "$OS_RELEASE_FILE" 2>/dev/null | head -n 1)
    value=${value#\"}
    value=${value%\"}
    value=${value#\'}
    value=${value%\'}
    printf '%s' "$value"
}

check_alt_linux() {
    [ -r "$OS_RELEASE_FILE" ] || die "не удалось определить дистрибутив: отсутствует /etc/os-release"
    local os_id os_like os_name
    os_id=$(os_release_value ID)
    os_like=$(os_release_value ID_LIKE)
    os_name=$(os_release_value NAME)
    case " $os_id $os_like " in
        *" altlinux "*)
            return 0
            ;;
    esac
    case " $os_name " in
        *" ALT "*)
            return 0
            ;;
    esac
    die "скрипт предназначен для ALT Linux; обнаружена система: ${os_name:-неизвестно} (ID=${os_id:-неизвестно})"
}

check_architecture() {
    UNAME_ARCH=$(uname -m 2>/dev/null) || die "не удалось определить архитектуру через uname -m"
    [ -n "$UNAME_ARCH" ] || die "не удалось определить архитектуру через uname -m"
    case " $SUPPORTED_ARCHES " in
        *" $UNAME_ARCH "*)
            return 0
            ;;
    esac
    die "неподдерживаемая архитектура: $UNAME_ARCH (поддерживаются только $SUPPORTED_ARCHES при наличии опубликованного RPM)"
}

check_system() {
    check_architecture
    require_command curl
    require_command python3
    require_command sha256sum
    require_command mktemp
    require_command wc
    require_command sed
    require_command head
    require_command awk
    if [ "$PACKAGE_FORMAT" = "rpm" ]; then
        check_alt_linux
        require_command rpm
        require_command apt-get
    fi
}

ensure_tmp_dir() {
    if [ -z "$TMP_DIR" ]; then
        TMP_DIR=$(mktemp -d) || die "не удалось создать временный каталог через mktemp"
        [ -d "$TMP_DIR" ] || die "не удалось создать временный каталог через mktemp"
    fi
}

fetch_release() {
    ensure_tmp_dir
    local json_path="$TMP_DIR/release.json"
    local body_path="$TMP_DIR/release-body.txt"
    local http_code rc parsed parse_err

    http_code=$(curl \
        --silent \
        --show-error \
        --location \
        --proto '=https' \
        --proto-redir '=https' \
        --tlsv1.2 \
        --connect-timeout 15 \
        --max-time 60 \
        --retry 2 \
        --retry-delay 1 \
        --output "$json_path" \
        --write-out '%{http_code}' \
        "$RELEASE_API_URL" 2>"$TMP_DIR/curl.err")
    rc=$?

    if [ "$rc" -ne 0 ]; then
        die "не удалось получить данные релиза с GitHub API: сетевая ошибка (curl, код $rc)"
    fi
    case "$http_code" in
        200)
            ;;
        404)
            die "у репозитория нет опубликованных релизов GitHub (HTTP 404)"
            ;;
        403|429)
            die "GitHub API отклонил запрос (HTTP $http_code): возможно, превышен лимит запросов"
            ;;
        *)
            die "GitHub API вернул неожиданный HTTP-статус: $http_code"
            ;;
    esac
    [ -s "$json_path" ] || die "GitHub API вернул пустой ответ"

    parsed=$(python3 - "$json_path" "$body_path" 2>"$TMP_DIR/parse.err" <<'PY'
import json
import sys

json_path, body_path = sys.argv[1], sys.argv[2]
try:
    with open(json_path, encoding="utf-8") as fh:
        data = json.load(fh)
except Exception as exc:
    print(f"некорректный JSON в ответе GitHub API: {exc}", file=sys.stderr)
    sys.exit(10)

if not isinstance(data, dict):
    print("ответ GitHub API не является JSON-объектом", file=sys.stderr)
    sys.exit(11)
if data.get("draft") is True or data.get("prerelease") is True:
    print("последний релиз является черновиком или предварительным релизом", file=sys.stderr)
    sys.exit(12)

tag = data.get("tag_name")
if not isinstance(tag, str) or not tag.strip():
    print("в ответе GitHub API отсутствует tag_name", file=sys.stderr)
    sys.exit(13)
tag = tag.strip()
if any(ch in tag for ch in "\t\r\n"):
    print("некорректный tag_name в ответе GitHub API", file=sys.stderr)
    sys.exit(14)

assets = data.get("assets")
if not isinstance(assets, list):
    print("в ответе GitHub API отсутствует список assets", file=sys.stderr)
    sys.exit(15)

lines = [f"TAG\t{tag}"]
for asset in assets:
    if not isinstance(asset, dict):
        continue
    name = asset.get("name")
    url = asset.get("browser_download_url")
    size = asset.get("size", 0)
    if not isinstance(name, str) or not isinstance(url, str):
        continue
    if not name or any(ch in name for ch in "\t\r\n"):
        continue
    if not isinstance(size, int) or size < 0:
        size = 0
    lines.append(f"ASSET\t{name}\t{url}\t{size}")

body = data.get("body")
try:
    with open(body_path, "w", encoding="utf-8") as fh:
        fh.write(body if isinstance(body, str) else "")
except OSError:
    pass

print("\n".join(lines))
PY
    )
    rc=$?
    if [ "$rc" -ne 0 ]; then
        parse_err=$(head -n 5 "$TMP_DIR/parse.err" 2>/dev/null)
        die "${parse_err:-не удалось разобрать ответ GitHub API (код $rc)}"
    fi

    RELEASE_TAG=""
    ASSET_NAMES=()
    ASSET_URLS=()
    ASSET_SIZES=()
    local kind field1 field2 field3
    while IFS=$'\t' read -r kind field1 field2 field3; do
        case "$kind" in
            TAG)
                RELEASE_TAG="$field1"
                ;;
            ASSET)
                ASSET_NAMES+=("$field1")
                ASSET_URLS+=("$field2")
                ASSET_SIZES+=("${field3:-0}")
                ;;
        esac
    done <<< "$parsed"

    [ -n "$RELEASE_TAG" ] || die "в ответе GitHub API не найден тег релиза"
    if [[ ! "$RELEASE_TAG" =~ ^v?[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
        die "неподдерживаемый формат тега релиза: $RELEASE_TAG"
    fi
    VERSION="${RELEASE_TAG#v}"
}

select_rpm() {
    SELECTED_NAME=""
    SELECTED_URL=""
    SELECTED_SIZE="0"
    local -a candidate_indices=()
    local -a version_indices=()
    local i name url size escaped_version

    for i in "${!ASSET_NAMES[@]}"; do
        name="${ASSET_NAMES[$i]}"
        case "$name" in
            *-debuginfo-*|*-debugsource-*|*-debug-*)
                continue
                ;;
        esac
        if [[ "$name" =~ ^camera-recorder-[0-9][A-Za-z0-9._+~-]*-[A-Za-z0-9._+~]+\.${UNAME_ARCH}\.rpm$ ]]; then
            candidate_indices+=("$i")
        fi
    done

    if [ "${#candidate_indices[@]}" -eq 0 ]; then
        local available=""
        if [ "${#ASSET_NAMES[@]}" -gt 0 ]; then
            available=$(printf '%s' "${ASSET_NAMES[*]}")
            die "в релизе $VERSION нет RPM для архитектуры $UNAME_ARCH (доступные файлы: $available)"
        fi
        die "в релизе $VERSION нет файлов пакетов; RPM для архитектуры $UNAME_ARCH отсутствует"
    fi

    if [ "${#candidate_indices[@]}" -gt 1 ]; then
        escaped_version="${VERSION//./\\.}"
        for i in "${candidate_indices[@]}"; do
            name="${ASSET_NAMES[$i]}"
            if [[ "$name" =~ ^camera-recorder-${escaped_version}-[A-Za-z0-9._+~]+\.${UNAME_ARCH}\.rpm$ ]]; then
                version_indices+=("$i")
            fi
        done
        if [ "${#version_indices[@]}" -eq 1 ]; then
            candidate_indices=("${version_indices[0]}")
        else
            local names=""
            for i in "${candidate_indices[@]}"; do
                names="$names ${ASSET_NAMES[$i]}"
            done
            die "неоднозначный выбор RPM для архитектуры $UNAME_ARCH: подходят несколько файлов:$names"
        fi
    fi

    i="${candidate_indices[0]}"
    SELECTED_NAME="${ASSET_NAMES[$i]}"
    SELECTED_URL="${ASSET_URLS[$i]}"
    SELECTED_SIZE="${ASSET_SIZES[$i]}"

    case "$SELECTED_NAME" in
        camera-recorder-*.rpm)
            ;;
        *)
            die "неожиданное имя пакета: $SELECTED_NAME"
            ;;
    esac
    case "$SELECTED_NAME" in
        *[!A-Za-z0-9._+-]*)
            die "недопустимые символы в имени пакета: $SELECTED_NAME"
            ;;
    esac
    case "$SELECTED_URL" in
        https://*)
            ;;
        *)
            die "URL пакета должен использовать HTTPS: $SELECTED_URL"
            ;;
    esac
    case "$SELECTED_SIZE" in
        ''|*[!0-9]*)
            SELECTED_SIZE="0"
            ;;
    esac
}

select_appimage() {
    SELECTED_NAME=""
    SELECTED_URL=""
    SELECTED_SIZE="0"
    local -a candidate_indices=()
    local -a version_indices=()
    local i name url size escaped_version
    for i in "${!ASSET_NAMES[@]}"; do
        name="${ASSET_NAMES[$i]}"
        case "$name" in
            *-debuginfo-*|*-debugsource-*|*-debug-*) continue ;;
        esac
        if [[ "$name" =~ ^camera-recorder-[0-9][A-Za-z0-9._+~-]*-${UNAME_ARCH}\.AppImage$ ]]; then
            candidate_indices+=("$i")
        fi
    done
    if [ "${#candidate_indices[@]}" -eq 0 ]; then
        local available=""
        if [ "${#ASSET_NAMES[@]}" -gt 0 ]; then
            available=$(printf '%s' "${ASSET_NAMES[*]}")
            die "в релизе $VERSION нет AppImage для архитектуры $UNAME_ARCH (доступные файлы: $available)"
        fi
        die "в релизе $VERSION нет AppImage; файлы релиза отсутствуют"
    fi
    if [ "${#candidate_indices[@]}" -gt 1 ]; then
        escaped_version="${VERSION//./\\.}"
        for i in "${candidate_indices[@]}"; do
            name="${ASSET_NAMES[$i]}"
            if [[ "$name" =~ ^camera-recorder-${escaped_version}-${UNAME_ARCH}\.AppImage$ ]]; then
                version_indices+=("$i")
            fi
        done
        if [ "${#version_indices[@]}" -eq 1 ]; then
            candidate_indices=("${version_indices[0]}")
        else
            local names=""
            for i in "${candidate_indices[@]}"; do names="$names ${ASSET_NAMES[$i]}"; done
            die "неоднозначный выбор AppImage для архитектуры $UNAME_ARCH: подходят несколько файлов:$names"
        fi
    fi
    i="${candidate_indices[0]}"
    SELECTED_NAME="${ASSET_NAMES[$i]}"
    SELECTED_URL="${ASSET_URLS[$i]}"
    SELECTED_SIZE="${ASSET_SIZES[$i]}"
    case "$SELECTED_NAME" in camera-recorder-*.AppImage) ;; *) die "неожиданное имя AppImage: $SELECTED_NAME" ;; esac
    case "$SELECTED_NAME" in *[!A-Za-z0-9._+-]*) die "недопустимые символы в имени AppImage: $SELECTED_NAME" ;; esac
    case "$SELECTED_URL" in https://*) ;; *) die "URL AppImage должен использовать HTTPS: $SELECTED_URL" ;; esac
    case "$SELECTED_SIZE" in ''|*[!0-9]*) SELECTED_SIZE="0" ;; esac
}

get_appimage_dir() {
    printf '%s' "${XDG_DATA_HOME:-$HOME/.local/share}/camera-recorder"
}

get_appimage_version() {
    local app_dir app_image version_file version
    app_dir=$(get_appimage_dir)
    app_image="$app_dir/camera-recorder.AppImage"
    version_file="$app_dir/version"
    [ -x "$app_image" ] || return 1
    [ -f "$version_file" ] || return 1
    version=$(head -n 1 "$version_file" | tr -d '[:space:]')
    [ -n "$version" ] || return 2
    printf '%s' "$version"
}

get_installed_version() {
    if ! rpm -q --quiet "$PACKAGE_NAME" >/dev/null 2>&1; then
        return 1
    fi
    local current
    current=$(rpm -q --qf '%{VERSION}' "$PACKAGE_NAME" 2>/dev/null | head -n 1 | tr -d '[:space:]')
    if [ -z "$current" ]; then
        return 2
    fi
    printf '%s' "$current"
    return 0
}

compare_versions() {
    local first="$1"
    local second="$2"
    if [ "$first" = "$second" ]; then
        printf '0'
        return 0
    fi
    if [ "$(printf '%s\n%s\n' "$first" "$second" | sort -V | head -n 1)" = "$first" ]; then
        printf '%s' "-1"
    else
        printf '%s' "1"
    fi
}

confirm_downgrade() {
    local current="$1"
    local target="$2"
    if [ "$ALLOW_DOWNGRADE" -eq 1 ]; then
        log "Понижение версии разрешено параметром --allow-downgrade."
        return 0
    fi
    if [ -r /dev/tty ] && [ -w /dev/tty ] && (: < /dev/tty) 2>/dev/null && (: > /dev/tty) 2>/dev/null; then
        printf 'Установленная версия %s новее доступной %s. Понизить версию? [y/N]: ' "$current" "$target" > /dev/tty
        local answer=""
        IFS= read -r answer < /dev/tty || answer=""
        case "$answer" in
            y|Y|yes|YES|д|Д|да|ДА)
                return 0
                ;;
            *)
                return 1
                ;;
        esac
    fi
    return 1
}

check_package_availability() {
    local url="$1"
    local http_code rc

    http_code=$(curl \
        --silent \
        --show-error \
        --location \
        --head \
        --proto '=https' \
        --proto-redir '=https' \
        --tlsv1.2 \
        --connect-timeout 15 \
        --max-time 60 \
        --output /dev/null \
        --write-out '%{http_code}' \
        "$url" 2>"$TMP_DIR/head.err")
    rc=$?
    if [ "$rc" -ne 0 ]; then
        die "не удалось проверить доступность пакета: сетевая ошибка (curl, код $rc)"
    fi
    if [ "$http_code" = "200" ]; then
        return 0
    fi

    http_code=$(curl \
        --silent \
        --show-error \
        --location \
        --range 0-0 \
        --proto '=https' \
        --proto-redir '=https' \
        --tlsv1.2 \
        --connect-timeout 15 \
        --max-time 60 \
        --output /dev/null \
        --write-out '%{http_code}' \
        "$url" 2>"$TMP_DIR/range.err")
    rc=$?
    if [ "$rc" -ne 0 ]; then
        die "не удалось проверить доступность пакета: сетевая ошибка (curl, код $rc)"
    fi
    case "$http_code" in
        200|206)
            return 0
            ;;
        *)
            die "пакет $SELECTED_NAME недоступен для скачивания (HTTP $http_code)"
            ;;
    esac
}

download_package() {
    local destination="$TMP_DIR/package/$SELECTED_NAME"
    mkdir -p "$TMP_DIR/package" || die "не удалось создать каталог для загрузки пакета"
    local http_code rc size

    http_code=$(curl \
        --silent \
        --show-error \
        --location \
        --proto '=https' \
        --proto-redir '=https' \
        --tlsv1.2 \
        --connect-timeout 15 \
        --max-time 900 \
        --retry 2 \
        --retry-delay 1 \
        --output "$destination" \
        --write-out '%{http_code}' \
        "$SELECTED_URL" 2>"$TMP_DIR/download.err")
    rc=$?
    if [ "$rc" -ne 0 ]; then
        die "ошибка загрузки пакета $SELECTED_NAME: сетевая ошибка (curl, код $rc)"
    fi
    case "$http_code" in
        200)
            ;;
        *)
            die "ошибка загрузки пакета $SELECTED_NAME: HTTP $http_code"
            ;;
    esac
    [ -f "$destination" ] || die "загруженный пакет не найден: $destination"
    size=$(wc -c < "$destination" | tr -d '[:space:]')
    [ -n "$size" ] || size=0
    if [ "$size" -le 0 ]; then
        die "загруженный пакет пуст: $SELECTED_NAME"
    fi
    if [ "$SELECTED_SIZE" -gt 0 ] && [ "$size" -ne "$SELECTED_SIZE" ]; then
        die "размер загруженного файла ($size байт) не совпадает с размером в метаданных релиза ($SELECTED_SIZE байт)"
    fi
    printf '%s' "$destination"
}

find_checksum_for_package() {
    local manifest="$1"
    awk -v target="$SELECTED_NAME" '
        {
            hash = tolower($1)
            name = $2
            sub(/^\*/, "", name)
            sub(/^\.\//, "", name)
            count = split(name, parts, "/")
            base = parts[count]
            if (base == target && hash ~ /^[0-9a-f]{64}$/) {
                print hash
                exit
            }
        }
    ' "$manifest" 2>/dev/null
}

verify_checksum() {
    local package_path="$1"
    local manifest_names=()
    local manifest_urls=()
    local i name url lower found_any=0 expected="" source="" manifest_path=""
    local checksum_asset_failed=0

    for i in "${!ASSET_NAMES[@]}"; do
        name="${ASSET_NAMES[$i]}"
        url="${ASSET_URLS[$i]}"
        lower=$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]')
        case "$lower" in
            *sha256*|*checksum*)
                if [ "$name" != "$SELECTED_NAME" ]; then
                    manifest_names+=("$name")
                    manifest_urls+=("$url")
                fi
                ;;
        esac
    done

    for i in "${!manifest_names[@]}"; do
        name="${manifest_names[$i]}"
        url="${manifest_urls[$i]}"
        found_any=1
        case "$url" in
            https://*)
                ;;
            *)
                warn "файл контрольных сумм $name имеет небезопасный URL; проверка по нему пропущена"
                continue
                ;;
        esac
        case "$name" in
            *[!A-Za-z0-9._+-]*)
                warn "файл контрольных сумм имеет недопустимое имя: $name; проверка по нему пропущена"
                continue
                ;;
        esac
        manifest_path="$TMP_DIR/checksums/$name"
        mkdir -p "$TMP_DIR/checksums" || die "не удалось создать каталог для контрольных сумм"
        local http_code rc
        http_code=$(curl \
            --silent \
            --show-error \
            --location \
            --proto '=https' \
            --proto-redir '=https' \
            --tlsv1.2 \
            --connect-timeout 15 \
            --max-time 60 \
            --output "$manifest_path" \
            --write-out '%{http_code}' \
            "$url" 2>"$TMP_DIR/checksum-download.err")
        rc=$?
        if [ "$rc" -ne 0 ] || [ "$http_code" != "200" ]; then
            checksum_asset_failed=1
            warn "не удалось загрузить файл контрольных сумм $name (curl $rc, HTTP $http_code)"
            continue
        fi
        [ -s "$manifest_path" ] || continue
        expected=$(find_checksum_for_package "$manifest_path")
        if [ -n "$expected" ]; then
            source="$name"
            break
        fi
    done

    if [ -z "$expected" ] && [ -s "$TMP_DIR/release-body.txt" ]; then
        expected=$(find_checksum_for_package "$TMP_DIR/release-body.txt")
        if [ -n "$expected" ]; then
            source="описание релиза GitHub"
        fi
    fi

    if [ -z "$expected" ]; then
        if [ "$checksum_asset_failed" -eq 1 ]; then
            warn "файлы контрольных сумм в релизе есть, но не удалось проверить ни один из них; целостность пакета не проверена"
        else
            warn "в релизе $VERSION нет опубликованной SHA-256 для $SELECTED_NAME; целостность пакета криптографически не проверялась"
        fi
        return 0
    fi

    local actual
    actual=$(sha256sum "$package_path" | awk '{print tolower($1)}')
    if [ "$actual" != "$expected" ]; then
        die "SHA-256 загруженного пакета не совпадает с контрольной суммой из $source (ожидалось $expected, получено $actual)"
    fi
    log "SHA-256 подтверждена по источнику: $source"
}

run_install() {
    local current=""
    local current_rc=0
    local downgrade=0
    ensure_tmp_dir

    current=$(get_installed_version)
    current_rc=$?
    if [ "$current_rc" -eq 2 ]; then
        die "не удалось определить версию установленного пакета $PACKAGE_NAME"
    fi

    if [ "$current_rc" -eq 0 ]; then
        local cmp
        cmp=$(compare_versions "$current" "$VERSION")
        if [ "$cmp" = "0" ]; then
            log "Camera Recorder версии $VERSION уже установлена; обновление не требуется."
            return 0
        fi
        if [ "$cmp" = "1" ]; then
            log "Установленная версия: $current. Доступная версия: $VERSION."
            if ! confirm_downgrade "$current" "$VERSION"; then
                die "установленная версия $current новее доступной $VERSION; автоматическое понижение не выполнено (для явного подтверждения используйте --allow-downgrade)"
            fi
            downgrade=1
        else
            log "Установленная версия: $current. Доступная для обновления версия: $VERSION."
        fi
    else
        log "Camera Recorder не установлена. Устанавливаемая версия: $VERSION."
    fi

    log "Выбран пакет: $SELECTED_NAME"

    local package_path download_rc=0
    package_path=$(download_package) || download_rc=$?
    if [ "$download_rc" -ne 0 ]; then
        exit "$download_rc"
    fi
    [ -n "$package_path" ] || die "не удалось получить путь к загруженному пакету"
    verify_checksum "$package_path"

    local -a apt_cmd=(apt-get install -y)
    if [ "$downgrade" -eq 1 ]; then
        apt_cmd+=(-o APT::Get::allow-downgrade=true)
    fi
    apt_cmd+=(-- "$package_path")
    local apt_log="$TMP_DIR/apt-get.log"

    local rc=0
    if [ "$(id -u)" -eq 0 ]; then
        log "Установка через apt-get от имени root..."
        "${apt_cmd[@]}" </dev/null 2>&1 | tee "$apt_log"
        rc=${PIPESTATUS[0]}
    else
        require_command sudo
        log "Для установки требуются права администратора; используется sudo."
        sudo "${apt_cmd[@]}" </dev/null 2>&1 | tee "$apt_log"
        rc=${PIPESTATUS[0]}
    fi
    if [ "$rc" -ne 0 ]; then
        die "apt-get завершился с ошибкой (код возврата $rc)"
    fi
    log "Готово: Camera Recorder версии $VERSION установлена."
}

run_install_appimage() {
    local data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
    local app_dir="$data_home/camera-recorder"
    local app_dest="$app_dir/camera-recorder.AppImage"
    local version_file="$app_dir/version"
    local desktop_dir="$data_home/applications"
    local icons_dir="$data_home/icons/hicolor"
    local current="" current_rc=0
    ensure_tmp_dir
    current=$(get_appimage_version)
    current_rc=$?
    if [ "$current_rc" -eq 2 ]; then die "не удалось определить версию установленного AppImage"; fi
    if [ "$current_rc" -eq 0 ]; then
        local cmp
        cmp=$(compare_versions "$current" "$VERSION")
        if [ "$cmp" = "0" ] && [ -f "$desktop_dir/$APP_ID.desktop" ] && [ -x "$app_dest" ]; then
            log "Camera Recorder AppImage версии $VERSION уже установлена; обновление не требуется."
            return 0
        fi
        if [ "$cmp" = "1" ]; then
            log "Установленная версия: $current. Доступная версия: $VERSION."
            if ! confirm_downgrade "$current" "$VERSION"; then
                die "установленная версия $current новее доступной $VERSION; автоматическое понижение не выполнено (для явного подтверждения используйте --allow-downgrade)"
            fi
        else
            log "Установленная версия: $current. Доступная для обновления версия: $VERSION."
        fi
    else
        log "Camera Recorder AppImage не установлена. Устанавливаемая версия: $VERSION."
    fi
    log "Выбран AppImage: $SELECTED_NAME"
    local package_path download_rc=0
    package_path=$(download_package) || download_rc=$?
    if [ "$download_rc" -ne 0 ]; then exit "$download_rc"; fi
    [ -n "$package_path" ] || die "не удалось получить путь к загруженному AppImage"
    verify_checksum "$package_path"
    chmod 755 "$package_path" || die "не удалось сделать AppImage исполняемым"
    local extract_dir="$TMP_DIR/appimage-extract"
    mkdir -p "$extract_dir" || die "не удалось создать каталог для распаковки AppImage"
    if ! (cd "$extract_dir" && "$package_path" --appimage-extract >/dev/null 2>&1); then
        die "не удалось распаковать AppImage для установки ярлыка и иконок"
    fi
    local extracted="$extract_dir/squashfs-root"
    local source_desktop="$extracted/$APP_ID.desktop"
    [ -f "$source_desktop" ] || source_desktop="$extracted/usr/share/applications/$APP_ID.desktop"
    [ -f "$source_desktop" ] || die "в AppImage не найден $APP_ID.desktop"
    mkdir -p "$app_dir" "$desktop_dir" "$icons_dir" || die "не удалось создать пользовательские каталоги приложения"
    rm -f "$desktop_dir/$LEGACY_APP_ID.desktop" "$icons_dir/scalable/apps/$LEGACY_APP_ID.svg" "$icons_dir/symbolic/apps/$LEGACY_APP_ID-symbolic.svg" "$icons_dir"/*/apps/"$LEGACY_APP_ID".png
    install -m 755 "$package_path" "$app_dest.new" || die "не удалось установить AppImage"
    mv -f "$app_dest.new" "$app_dest" || die "не удалось заменить установленный AppImage"
    python3 - "$source_desktop" "$desktop_dir/$APP_ID.desktop" "$app_dest" <<'PYEMBED' || die "не удалось создать desktop-файл"
import sys
src, dst, executable = sys.argv[1:4]
lines = open(src, encoding="utf-8").read().splitlines()
out = []
seen_exec = False
for line in lines:
    if line.startswith("Exec="):
        escaped = executable.replace("\\", "\\\\").replace('"', '\\"')
        out.append(f'Exec="{escaped}"')
        seen_exec = True
    elif line.startswith("TryExec="):
        continue
    else:
        out.append(line)
if not seen_exec:
    out.append(f'Exec="{executable}"')
with open(dst, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")
PYEMBED
    if [ -d "$extracted/usr/share/icons/hicolor" ]; then
        cp -a "$extracted/usr/share/icons/hicolor/." "$icons_dir/" || die "не удалось установить иконки AppImage"
    else
        die "в AppImage не найдены иконки hicolor"
    fi
    printf '%s\n' "$VERSION" > "$version_file"
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q "$desktop_dir" >/dev/null 2>&1 || :
    fi
    if command -v gtk4-update-icon-cache >/dev/null 2>&1; then
        gtk4-update-icon-cache --force --quiet --ignore-theme-index --include-image-data "$icons_dir" >/dev/null 2>&1 || rm -f "$icons_dir/icon-theme.cache"
    elif command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache --force --quiet --ignore-theme-index --include-image-data "$icons_dir" >/dev/null 2>&1 || rm -f "$icons_dir/icon-theme.cache"
    fi
    log "Готово: Camera Recorder AppImage версии $VERSION установлена в $app_dest."
    log "Ярлык: $desktop_dir/$APP_ID.desktop; иконки: $icons_dir."
}

run_check() {
    local current=""
    local current_rc=0
    ensure_tmp_dir

    log "Последняя доступная версия: $VERSION"
    log "Подходящий пакет: $SELECTED_NAME"
    check_package_availability "$SELECTED_URL"
    log "Пакет доступен для скачивания: $SELECTED_URL"

    if [ "$PACKAGE_FORMAT" = "appimage" ]; then
        current=$(get_appimage_version)
    else
        current=$(get_installed_version)
    fi
    current_rc=$?
    if [ "$current_rc" -eq 2 ]; then
        die "не удалось определить версию установленного пакета $PACKAGE_NAME"
    fi
    if [ "$current_rc" -eq 0 ]; then
        local cmp
        cmp=$(compare_versions "$current" "$VERSION")
        if [ "$cmp" = "0" ]; then
            log "Установленная версия: $current (актуальна)."
        elif [ "$cmp" = "1" ]; then
            log "Установленная версия: $current (новее доступной)."
        else
            log "Установленная версия: $current; доступно обновление до $VERSION."
        fi
    else
        log "Camera Recorder не установлена; доступна установка версии $VERSION."
    fi
}

main() {
    parse_args "$@"

    if [ "$MODE" = "help" ]; then
        usage
        exit 0
    fi

    require_command mktemp
    require_command curl
    require_command python3

    if [ "$MODE" = "version" ]; then
        fetch_release
        printf '%s\n' "$VERSION"
        exit 0
    fi

    check_system
    fetch_release
    if [ "$PACKAGE_FORMAT" = "appimage" ]; then
        select_appimage
    else
        select_rpm
    fi

    if [ "$MODE" = "check" ]; then
        run_check
        exit 0
    fi

    if [ "$PACKAGE_FORMAT" = "appimage" ]; then
        run_install_appimage
    else
        run_install
    fi
}

main "$@"
