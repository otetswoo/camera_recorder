# Участие в разработке Camera Recorder

[Русский](#русский) · [English](#english)

---

## Русский

Спасибо за интерес к проекту. Проект разрабатывается для ALT Linux 11, GNOME 48, Wayland и
x86_64 и использует Python 3, GTK4/PyGObject, GStreamer, V4L2 и опциональные OpenCV/ONNX
Runtime.

### Настройка среды разработки

Установите системные зависимости, перечисленные в [README.md](README.md#6-установка), затем
запустите приложение и тесты из корня репозитория:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 -m camera_recorder --gui-selftest --seconds 3
```

Для команд, которые запускают модуль приложения напрямую, запускайте их из `python/` или
задайте `PYTHONPATH=python`. Опциональные зависимости размытия можно установить в
`python/.blur-deps`, как описано в README. Не устанавливайте пакеты в систему только ради
того, чтобы тесты прошли.

### Рекомендации

- Поддерживайте совместимость кода Python с Python 3.10+ и придерживайтесь существующего
  простого стиля: сначала стандартная библиотека, небольшие модули, понятные имена и никаких
  лишних абстракций.
- Виджеты GTK должны обновляться только в главном потоке GTK. Блокирующие операции V4L2,
  GStreamer или кодировщика не должны выполняться в главном цикле.
- Не жёстко прописывайте в коде приложения, тестах или документации модели камер, серийные
  номера, пути `/dev/videoN` или пути с личной машины.
- Аппаратные тесты должны использовать реальное обнаружение устройств и пропускаться, когда
  переменная `CAMERA_RECORDER_HW=1` не задана. Никогда не превращайте недоступную камеру,
  микрофон или кодировщик в искусственно успешный результат.
- Добавляйте или обновляйте модульные, GUI- или интеграционные тесты для изменений поведения.
  Поведение, зависящее от оборудования, также должно быть отражено в соответствующем отчёте
  или журнале изменений.
- Не добавляйте в репозиторий личные записи, кадры, файлы конфигурации, журналы, кэши,
  виртуальные окружения, локальные зависимости, результаты сборки или настройки IDE.
- Обновляйте `CHANGELOG.md` при изменениях, заметных пользователю. Не меняйте версию проекта
  и не создавайте тег релиза без согласования с сопровождающим.

### Лицензирование и сторонние материалы

Camera Recorder распространяется под лицензией GNU GPL v3.0 only (`GPL-3.0-only`). Отправляя
свой вклад, вы соглашаетесь, что он предоставляется на тех же условиях, если в файле явно не
указано иное. Вносите только код или материалы, на которые у вас есть право на таких
условиях.

Не добавляйте код, бинарные файлы, модели, шрифты, иконки и другие ресурсы с несовместимой
или неизвестной лицензией. При добавлении стороннего компонента укажите его название, версию,
лицензию, источник и признак распространения в составе проекта и обновите
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Разрешительная лицензия Python-пакета не
является достаточным доказательством для распространяемой модели или бинарного файла:
проверьте лицензию модели или бинарного файла и сохраните её уведомления.

### Pull request

- Делайте каждый pull request сфокусированным и описывайте, что изменилось и зачем.
- Указывайте, какие тесты были запущены, а какие проверки пропущены или недоступны; включайте
  сведения об оборудовании только в анонимизированном виде.
- Не включайте секреты, токены, персональные данные, приватные журналы или пути, зависящие от
  конкретной машины.
- Сохраняйте существующие изменения пользователя и не относящиеся к задаче файлы.
- Не добавляйте автоматическую публикацию, push или рабочие процессы релиза.

---

## English

Thank you for considering a contribution. The project is developed for ALT Linux 11,
GNOME 48, Wayland, x86_64 and uses Python 3, GTK4/PyGObject, GStreamer, V4L2 and optional
OpenCV/ONNX Runtime.

### Development setup

Install the system dependencies listed in [README.md](README.md#6-installation),
then run the application and tests from the repository root:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 -m camera_recorder --gui-selftest --seconds 3
```

For commands that launch the application module directly, run them from `python/` or set
`PYTHONPATH=python`. Optional blur dependencies can be installed into `python/.blur-deps` as
described in the README. Do not install packages into the system just to make tests pass.

### Guidelines

- Keep the Python code compatible with Python 3.10+ and follow the existing straightforward
  style: standard library first, small modules, clear names and no unnecessary abstractions.
- GTK widgets must only be updated in the GTK main thread. Blocking V4L2, GStreamer or encoder
  operations must not run in the main loop.
- Do not hard-code camera models, serial numbers, `/dev/videoN` paths or paths from a personal
  machine in application code, tests or documentation.
- Hardware tests must use real discovery and must skip when `CAMERA_RECORDER_HW=1` is not set.
  Never turn an unavailable camera, microphone or encoder into a synthetic pass.
- Add or update unit, GUI or integration tests for behaviour changes. Hardware-dependent
  behavior should also be recorded in the relevant report or changelog.
- Do not commit personal recordings, frames, configuration files, logs, caches, virtual
  environments, local dependencies, build outputs or IDE settings.
- Update `CHANGELOG.md` for user-visible changes. Do not change the project version or create a
  release tag without maintainer agreement.

### Licensing and third-party material

Camera Recorder is licensed under GNU GPL v3.0 only (`GPL-3.0-only`). By submitting a
contribution, you agree that it is provided under the same license, unless a file explicitly
states otherwise. Only contribute code or material you have the right to submit under these
terms.

Do not add code, binaries, models, fonts, icons or other assets with an incompatible or
unknown license. When adding a third-party component, record its name, version, license, source
and whether it is distributed, and update [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). A
permissive license of a Python package is not sufficient evidence for a bundled model or
binary; verify the model/binary license and preserve its notices.

### Pull requests

- Keep each pull request focused and describe what changed and why.
- State which tests were run and which checks were skipped or unavailable; include relevant
  hardware details only in anonymized form.
- Do not include secrets, tokens, personal data, private logs or machine-specific paths.
- Preserve existing user changes and unrelated files.
- Do not add automatic publishing, push or release workflows.
