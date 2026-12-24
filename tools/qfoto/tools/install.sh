#!/usr/bin/env bash
# Set qfoto up in this checkout.
#
#   ./tools/install.sh             exiftool, FFmpeg, and qfoto in .venv
#   ./tools/install.sh --dev       also what its tests need
#   ./tools/install.sh --dry-run   say what would be done, and do nothing
#
# Homebrew installs the programs on a Mac, and apt on Debian or Ubuntu; elsewhere it says what to
# install. Only what is missing is installed, so it can be run again at any time.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv"
NEWEST=14 # Python 3.14: pi-heif, which reads HEIC, has no ready-made package for 3.15 yet
DRY=0
EXTRAS="raw"

for word in "$@"; do
  case "$word" in
    --dev) EXTRAS="raw,dev" ;;
    --dry-run) DRY=1 ;;
    -h | --help) while IFS= read -r line; do
      case "$line" in "#!"*) ;; "#"*) line="${line#\#}"; echo "${line# }" ;; *) break ;; esac
    done <"${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "install.sh: unknown option: $word (see --help)" >&2; exit 2 ;;
  esac
done

have() { command -v "$1" >/dev/null 2>&1; }
run() {
  printf '  $ %s\n' "$*"
  if [ "$DRY" -eq 0 ]; then "$@"; fi
}

# Whether a Python is one that all of qfoto's packages exist for: 3.10 to 3.$NEWEST.
suits() {
  local version
  have "$1" || return 1
  version="$("$1" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" || return 1
  [ "${version%%.*}" = 3 ] && [ "${version#*.}" -ge 10 ] && [ "${version#*.}" -le "$NEWEST" ]
}
find_python() {
  local minor=$NEWEST
  if suits python3; then PYTHON=python3; return; fi
  while [ "$minor" -ge 10 ]; do
    if suits "python3.$minor"; then PYTHON="python3.$minor"; return; fi
    minor=$((minor - 1))
  done
  PYTHON=""
}

echo "Programs"
find_python
missing=""
system="$(uname -s)"
if [ "$system" = Darwin ] && have brew; then
  have exiftool || missing="$missing exiftool"
  have ffmpeg || missing="$missing ffmpeg"
  if [ -z "$PYTHON" ] && [ ! -x "$VENV/bin/python" ]; then
    missing="$missing python@3.$NEWEST"
    PYTHON="python3.$NEWEST"
  fi
  # shellcheck disable=SC2086  # (a list of names)
  if [ -n "$missing" ]; then run brew install $missing; fi
elif [ "$system" = Linux ] && have apt-get; then
  have exiftool || missing="$missing libimage-exiftool-perl"
  have ffmpeg || missing="$missing ffmpeg"
  if [ ! -x "$VENV/bin/python" ] && ! { [ -n "$PYTHON" ] && "$PYTHON" -c 'import ensurepip' && [ "$DRY" -eq 0 ]; } >/dev/null 2>&1; then
    missing="$missing python3-venv"
  fi
  sudo=""
  if [ "$(id -u)" -ne 0 ]; then sudo=sudo; fi
  # shellcheck disable=SC2086
  if [ -n "$missing" ]; then run $sudo apt-get install -y $missing; fi
else
  have exiftool || missing="$missing exiftool"
  have ffmpeg || missing="$missing ffmpeg"
  if [ -n "$missing" ]; then echo "  Please install:$missing. (On a Mac, https://brew.sh makes that easy.)"; fi
fi
if [ -z "$missing" ]; then echo "  all there"; fi

echo "Python"
if [ -x "$VENV/bin/python" ]; then
  if ! suits "$VENV/bin/python"; then
    echo "install.sh: $VENV has a Python that qfoto's packages do not exist for. Remove that folder, and run this again." >&2
    exit 1
  fi
  echo "  using $VENV"
elif [ -n "$PYTHON" ]; then
  run "$PYTHON" -m venv "$VENV"
else
  echo "install.sh: qfoto needs a Python from 3.10 to 3.$NEWEST. Please install one, and run this again." >&2
  exit 1
fi

echo "qfoto"
if ! run "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -e "$ROOT[$EXTRAS]"; then
  echo "  Without rawpy, then: camera RAW files that have no full-size JPEG inside are left out."
  rest="${EXTRAS#raw}"
  run "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -e "$ROOT${rest:+[${rest#,}]}"
fi
if [ "$DRY" -eq 1 ]; then echo "(Nothing was done.)"; exit 0; fi
"$VENV/bin/qfoto" --version

cat <<END

Done. In each new Terminal window:

    cd "$ROOT" && source .venv/bin/activate

and then:

    qfoto
END
