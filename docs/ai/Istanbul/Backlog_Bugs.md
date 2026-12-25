# Bug backlog

Bugs discovered while working on this release train, in order. New entries go
at the end. Use `bora dev bug` to update them.

## Phase1-QfotoIntegration-b1: tools/install.sh accepts Python 3.15, which qfoto cannot be installed with

- **Status:** fixed
- **Severity:** high
- **Found:** 2026-12-25, Phase1-QfotoIntegration
- **Fixed by:** Phase1-QfotoIntegration, ticket 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto

On a Mac whose python3 is 3.15, tools/install.sh stops at 'Building wheel for pi-heif'. qfoto reads HEIC with pi-heif, whose newest release (1.4.0) has ready-made packages for Python 3.10 to 3.14 only, so pip tries to compile it. Likely cause: tools/install.sh only checks for 3.10 or newer; tools/qfoto/tools/install.sh already stops at 3.14. All packages of Caixa, Chattr, qfoto and qaudio exist ready-made for 3.14 on Apple silicon (checked 2026-12-25). Workaround: brew install python@3.14, remove .venv, tools/install.sh --python python3.14. Suggested fix: choose a Python from 3.10 to 3.14 as qfoto's script does, have Homebrew install 3.14 when there is none, and say what to do when .venv was made with a newer one.
