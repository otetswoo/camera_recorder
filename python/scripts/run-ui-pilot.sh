#!/bin/sh
# Запуск пилотного экземпляра Camera Recorder (вариант C).
#
# Изоляция:
#   * конфигурация, состояние, кэш и записи — в отдельном каталоге варианта;
#     XDG_DATA_HOME не переопределяется, чтобы сохранить системные и
#     пользовательские темы иконок (иначе GTK показывает иконки-заглушки);
#   * каждый запуск по умолчанию получает собственную D-Bus-сессию, поэтому
#     Gtk.Application с тем же Application ID не активирует уже открытое окно;
#   * Application ID, название приложения и иконки не изменяются.
#
# Камера устройства обычно эксклюзивна: для одновременного сравнения двух
# вариантов нужны две камеры или последовательный запуск.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

usage() {
    cat <<'EOF'
Использование: run-ui-pilot.sh C [параметры]

Параметры:
  --lang ru|en|auto   язык интерфейса в изолированной конфигурации
  --reset             сбросить конфигурацию и состояние только этого варианта
  --shared-session    не создавать отдельную D-Bus-сессию (будут доступны
                      системные порталы; повторный запуск активирует уже
                      открытое окно с тем же Application ID)
  --debug             включить подробный журнал приложения
  -h, --help          показать эту справку

Каталог изоляции по умолчанию:
  ${TMPDIR:-/tmp}/camera-recorder-pilot-$USER/C
Его можно изменить переменной CAMERA_RECORDER_PILOT_HOME.
EOF
}

if [ "$#" -lt 1 ]; then
    usage >&2
    exit 2
fi

case "$1" in
    -h|--help) usage; exit 0 ;;
esac

VARIANT=$(printf '%s' "$1" | tr '[:lower:]' '[:upper:]')
shift
if [ "$VARIANT" != "C" ]; then
    echo "Неизвестный вариант: $VARIANT (ожидается C)" >&2
    exit 2
fi

LANG_SETTING=""
RESET=0
SHARED_SESSION=0
DEBUG=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        --lang)
            [ "$#" -ge 2 ] || { echo "Нужно значение после --lang" >&2; exit 2; }
            LANG_SETTING=$2
            shift 2
            ;;
        --reset) RESET=1; shift ;;
        --shared-session) SHARED_SESSION=1; shift ;;
        --debug) DEBUG=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Неизвестный параметр: $1" >&2; usage >&2; exit 2 ;;
    esac
done

PILOT_HOME=${CAMERA_RECORDER_PILOT_HOME:-${TMPDIR:-/tmp}/camera-recorder-pilot-$USER}
BASE="$PILOT_HOME/$VARIANT"

if [ "$RESET" = 1 ]; then
    rm -rf "$BASE/config" "$BASE/state" "$BASE/cache"
fi

mkdir -p "$BASE/config" "$BASE/state" "$BASE/cache" "$BASE/videos"

XDG_CONFIG_HOME="$BASE/config"
XDG_STATE_HOME="$BASE/state"
XDG_CACHE_HOME="$BASE/cache"
XDG_VIDEOS_DIR="$BASE/videos"
export XDG_CONFIG_HOME XDG_STATE_HOME XDG_CACHE_HOME XDG_VIDEOS_DIR
export CAMERA_RECORDER_UI_PILOT="$VARIANT"
export PYTHONPATH="$PYTHON_DIR${PYTHONPATH:+:$PYTHONPATH}"

if [ -n "$LANG_SETTING" ]; then
    case "$LANG_SETTING" in
        ru|en|auto) ;;
        *) echo "--lang ожидает ru, en или auto" >&2; exit 2 ;;
    esac
    # Меняем только изолированную конфигурацию пилота, не пользовательскую.
    python3 - "$LANG_SETTING" <<'PY'
import sys
from camera_recorder.config import Config
from camera_recorder.utils.paths import config_path

config, _warning = Config.load()
config.language = sys.argv[1]
config.save(config_path())
PY
fi

echo "Camera Recorder — пилот UI, вариант $VARIANT"
echo "Изолированные данные: $BASE"
echo "Application ID и название приложения не изменяются."

if [ "$SHARED_SESSION" = 1 ]; then
    if [ "$DEBUG" = 1 ]; then
        exec python3 -m camera_recorder --debug
    fi
    exec python3 -m camera_recorder
fi

if command -v dbus-run-session >/dev/null 2>&1; then
    if [ "$DEBUG" = 1 ]; then
        exec dbus-run-session -- python3 -m camera_recorder --debug
    fi
    exec dbus-run-session -- python3 -m camera_recorder
fi

echo "dbus-run-session не найден: запуск в общей D-Bus-сессии." >&2
if [ "$DEBUG" = 1 ]; then
    exec python3 -m camera_recorder --debug
fi
exec python3 -m camera_recorder
