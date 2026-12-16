# Запрос на слияние / Pull request

## Описание / Summary

Опишите, что изменилось и почему.

Describe what changed and why.

## Проверки / Checks

- [ ] Синтаксическая проверка Python пройдена (`python3 -m compileall -q python/camera_recorder python/tests python/scripts`) / Python syntax check passed (`python3 -m compileall -q python/camera_recorder python/tests python/scripts`)
- [ ] Проверка структуры репозитория пройдена (`python3 python/scripts/check_repo.py`) / Repository structure check passed (`python3 python/scripts/check_repo.py`)
- [ ] Тесты пройдены (`python3 -m pytest -q`) / Tests passed (`python3 -m pytest -q`)
- [ ] Аппаратные тесты выполнены при необходимости (`CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware`), иначе указано, что не проверялось / Hardware tests were run if needed (`CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware`); otherwise state what was not tested
- [ ] Проверка `bash -n install.sh` пройдена / `bash -n install.sh` check passed
- [ ] Изменения покрыты тестами или в описании указано, что не удалось проверить / Changes are covered by tests or the report explains what could not be tested
- [ ] Не добавлены секреты, персональные данные, реальные записи, локальные пути, серийные номера и личные тестовые материалы / No secrets, personal data, real recordings, local paths, serial numbers or personal test materials were added
- [ ] Сторонние компоненты и `THIRD_PARTY_NOTICES.md` обновлены при необходимости / Third-party components and `THIRD_PARTY_NOTICES.md` were updated if needed
- [ ] `CHANGELOG.md` обновлён для заметных пользователю изменений / `CHANGELOG.md` was updated for user-visible changes

## Ограничения и заметки о проверке / Limitations / verification notes

Перечислите явно оставшиеся ограничения по аппаратуре, GUI, упаковке или окружению.

List unresolved hardware, GUI, packaging or environment limitations explicitly.
