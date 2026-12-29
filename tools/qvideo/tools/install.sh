#!/usr/bin/env bash
# Set qvideo up in this checkout.
#
#   ./tools/install.sh             FFmpeg, exiftool, and qvideo in .venv
#   ./tools/install.sh --dev       also what its tests need
#   ./tools/install.sh --dry-run   say what would be done, and do nothing
#
# Homebrew installs the programs on a Mac, and apt on Debian or Ubuntu; elsewhere it says what to
# install. Only what is missing is installed, so it can be run again at any time.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv"
NEW=14 # Homebrew's Python, when there is none that will do: 3.14
DRY=0
EXTRAS=""

for word in "$@"; do
  case "$word" in
    --dev) EXTRAS="[dev]" ;;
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

# Whether a Python is new enough: 3.10 or later.
suits() { have "$1" && "$1" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; }
PYTHON=""
for one in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python3.10; do
  if suits "$one"; then PYTHON="$one"; break; fi
done

echo "Programs"
missing=""
system="$(uname -s)"
if [ "$system" = Darwin ] && have brew; then
  have ffmpeg || missing="$missing ffmpeg"
  have exiftool || missing="$missing exiftool"
  if [ -z "$PYTHON" ] && [ ! -x "$VENV/bin/python" ]; then
    missing="$missing python@3.$NEW"
    PYTHON="python3.$NEW"
  fi
  # shellcheck disable=SC2086  # (a list of names)
  if [ -n "$missing" ]; then run brew install $missing; fi
elif [ "$system" = Linux ] && have apt-get; then
  have ffmpeg || missing="$missing ffmpeg"
  have exiftool || missing="$missing libimage-exiftool-perl"
  if [ ! -x "$VENV/bin/python" ] && ! { [ -n "$PYTHON" ] && "$PYTHON" -c 'import ensurepip'; } >/dev/null 2>&1; then
    missing="$missing python3-venv"
  fi
  sudo=""
  if [ "$(id -u)" -ne 0 ]; then sudo=sudo; fi
  # shellcheck disable=SC2086
  if [ -n "$missing" ]; then run $sudo apt-get install -y $missing; fi
elif ! have ffmpeg || ! have exiftool; then
  missing=" some"
  echo "  Please install FFmpeg (https://ffmpeg.org), which looks into videos and makes their stills, and exiftool"
  echo "  (https://exiftool.org), which reads what a camera wrote into them. (On a Mac, https://brew.sh makes that easy.)"
fi
if [ -z "$missing" ]; then echo "  all there"; fi

echo "Python"
if [ -x "$VENV/bin/python" ]; then
  if ! suits "$VENV/bin/python"; then
    echo "install.sh: $VENV has a Python older than 3.10. Remove that folder, and run this again." >&2
    exit 1
  fi
  echo "  using $VENV"
elif [ -n "$PYTHON" ]; then
  run "$PYTHON" -m venv "$VENV"
else
  echo "install.sh: qvideo needs Python 3.10 or later. Please install it, and run this again." >&2
  exit 1
fi

echo "qvideo"
run "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -e "$ROOT$EXTRAS"
if [ "$DRY" -eq 1 ]; then echo "(Nothing was done.)"; exit 0; fi
"$VENV/bin/qvideo" --version

cat <<END

Done. In each new Terminal window:

    cd "$ROOT" && source .venv/bin/activate

and then:

    qvideo
END
