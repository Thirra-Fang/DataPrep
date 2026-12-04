#!/usr/bin/env bash
set -euo pipefail

# Cross-build a standalone dependency-free Windows x86_64 EXE on Linux using an isolated Wine prefix
# and the official Windows Python 3.12 NuGet distribution (no interactive GUI installer required).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUTPUT_DIR="${REPO_ROOT}/releases"
OUTPUT_EXE="${OUTPUT_DIR}/DataPrep-windows-x86_64.exe"

PY_VERSION="${DATAPREP_WIN_PY_VERSION:-3.12.8}"
WORK_ROOT="${DATAPREP_WINE_WORK_ROOT:-/tmp/dataprep-wine-pybuild}"
export WINEPREFIX="${WORK_ROOT}/wineprefix"
export WINEARCH="win64"
export WINEDEBUG="-all"

mkdir -p "${WORK_ROOT}" "${OUTPUT_DIR}"

PY_DIR="${WINEPREFIX}/drive_c/python312"
PY_EXE="${PY_DIR}/python.exe"
NUPKG_PATH="${WORK_ROOT}/python.${PY_VERSION}.nupkg"

if [[ ! -f "${PY_EXE}" ]]; then
    echo "=== Initializing isolated Wine64 prefix at ${WINEPREFIX} ==="
    wineboot --init || true
    wineserver -w || true

    if [[ ! -f "${NUPKG_PATH}" ]]; then
        echo "=== Downloading official Windows Python ${PY_VERSION} (amd64) ==="
        curl -fL "https://www.nuget.org/api/v2/package/python/${PY_VERSION}" -o "${NUPKG_PATH}"
    fi

    echo "=== Extracting Windows Python into ${PY_DIR} ==="
    rm -rf "${WORK_ROOT}/py_extract" "${PY_DIR}"
    mkdir -p "${WORK_ROOT}/py_extract" "${PY_DIR}"
    python3 -c "
import zipfile, shutil, pathlib
with zipfile.ZipFile('${NUPKG_PATH}') as zf:
    zf.extractall('${WORK_ROOT}/py_extract')
src = pathlib.Path('${WORK_ROOT}/py_extract/tools')
dst = pathlib.Path('${PY_DIR}')
for item in src.iterdir():
    target = dst / item.name
    if item.is_dir():
        shutil.copytree(item, target)
    else:
        shutil.copy2(item, target)
"
fi

echo "=== Verifying Windows Python under Wine ==="
wine "${PY_EXE}" --version

echo "=== Installing pip, runtime dependencies, and PyInstaller in Wine Python ==="
wine "${PY_EXE}" -m ensurepip --upgrade
PIP_EXTRA=()
if [[ -n "${PIP_INDEX_URL:-}" ]]; then
    PIP_EXTRA+=(-i "${PIP_INDEX_URL}")
fi
wine "${PY_EXE}" -m pip install --no-cache-dir "${PIP_EXTRA[@]}" --upgrade pip
wine "${PY_EXE}" -m pip install --no-cache-dir "${PIP_EXTRA[@]}" \
    "numpy>=2.0.0,<3" "pandas>=2.2.0,<3" "matplotlib>=3.9.0" "seaborn>=0.13.0" "openpyxl>=3.1.0" "PySide6-Essentials>=6.7.0" pyinstaller

WIN_BUILD="${WORK_ROOT}/build"
WIN_DIST="${WORK_ROOT}/dist"
rm -rf "${WIN_BUILD}" "${WIN_DIST}"
mkdir -p "${WIN_BUILD}" "${WIN_DIST}"

WIN_ENTRY="$(winepath -w "${REPO_ROOT}/dataprep/desktop/main.py")"
WIN_HELP="$(winepath -w "${REPO_ROOT}/docs/GUI_HELP.md")"
WIN_BUILD_PATH="$(winepath -w "${WIN_BUILD}")"
WIN_DIST_PATH="$(winepath -w "${WIN_DIST}")"

echo "=== Running PyInstaller (Windows x86_64 --onefile --windowed) ==="
wine "${PY_EXE}" -m PyInstaller \
    --noconfirm \
    --clean \
    --onefile \
    --windowed \
    --distpath "${WIN_DIST_PATH}" \
    --workpath "${WIN_BUILD_PATH}" \
    --specpath "${WIN_BUILD_PATH}" \
    --name DataPrep-windows-x86_64 \
    --hidden-import matplotlib.backends.backend_qtagg \
    --hidden-import matplotlib.backends.backend_agg \
    --hidden-import matplotlib.backends.backend_svg \
    --hidden-import matplotlib.backends.backend_pdf \
    --exclude-module PySide6.QtWebEngineCore \
    --exclude-module PySide6.QtWebEngineWidgets \
    --exclude-module PySide6.QtWebEngineQuick \
    --exclude-module PySide6.Qt3DCore \
    --exclude-module PySide6.QtMultimedia \
    --exclude-module PySide6.QtQml \
    --exclude-module PySide6.QtQuick \
    --exclude-module PySide6.QtPdf \
    --exclude-module PySide6.QtSql \
    --exclude-module PySide6.QtNetwork \
    --exclude-module tkinter \
    --add-data "${WIN_HELP};docs" \
    "${WIN_ENTRY}"

cp -f "${WIN_DIST}/DataPrep-windows-x86_64.exe" "${OUTPUT_EXE}"
ls -lh "${OUTPUT_EXE}"
echo "Build succeeded: ${OUTPUT_EXE}"
