# Pull request

## Summary

Describe what changed and why.

## Checks

- [ ] Python syntax check passed (`python3 -m compileall -q python/camera_recorder python/tests python/scripts`)
- [ ] Repository structure check passed (`python3 python/scripts/check_repo.py`)
- [ ] Tests passed (`python3 -m pytest -q`)
- [ ] Hardware tests were run if needed (`CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware`); otherwise state what was not tested
- [ ] Changes are covered by tests or the report explains what could not be tested
- [ ] No secrets, personal data, real recordings, local paths, serial numbers or personal test materials were added
- [ ] Third-party components and `THIRD_PARTY_NOTICES.md` were updated if needed
- [ ] `CHANGELOG.md` was updated for user-visible changes

## Limitations / verification notes

List unresolved hardware, GUI, packaging or environment limitations explicitly.
