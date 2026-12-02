#!/usr/bin/env bash
# Build from the project venv. Keep generated work and spec files outside source.
set -euo pipefail
cd -- "$(dirname -- "$0")"
case "${1:-}" in
  --help|-h)
    printf '%s\n' 'Usage: ./build.sh [--help|--version]' \
      'Create .venv with python3 -m venv .venv, then install dependencies.txt.' \
      'Builds dist/SnapBeforeLinkingWithOtherOS for the current Linux architecture.'
    exit 0 ;;
  --version)
    exec python3 SnapBeforeLinkingWithOtherOS.py --version ;;
  '') ;;
  *) printf '%s\n' 'Unknown argument. Use ./build.sh --help.' >&2; exit 2 ;;
esac
if [[ $(uname -s) != Linux ]]; then
  printf '%s\n' 'This ZFS utility supports Linux builds.' >&2
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  printf '%s\n' 'Create .venv and install dependencies.txt first; see BUILDING.md.' >&2
  exit 1
fi
.venv/bin/python -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"'
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m PyInstaller --clean --noconfirm --onefile \
  --name SnapBeforeLinkingWithOtherOS --distpath dist --workpath build \
  --specpath build SnapBeforeLinkingWithOtherOS.py
# These exit during argparse handling and do not touch ZFS, mail or logs.
./dist/SnapBeforeLinkingWithOtherOS --help >/dev/null
./dist/SnapBeforeLinkingWithOtherOS --version
printf '%s\n' 'Build and CLI smoke checks passed: dist/SnapBeforeLinkingWithOtherOS'
