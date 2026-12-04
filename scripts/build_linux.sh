#!/usr/bin/env bash
set -euo pipefail

# Build a standalone dependency-free Linux x86_64 binary into releases/DataPrep-linux-x86_64.
# Default mode uses a Debian 12 (glibc 2.36) Docker container for wide Linux distro compatibility.
# Pass `--local` to build natively in the current host environment via uv/python.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUTPUT_DIR="${REPO_ROOT}/releases"
OUTPUT_BIN="${OUTPUT_DIR}/DataPrep-linux-x86_64"

mkdir -p "${OUTPUT_DIR}"

if [[ "${1:-}" == "--local" ]]; then
    echo "=== Building Linux standalone executable natively on host ==="
    VENV_DIR="${REPO_ROOT}/.venv-build-linux"
    if command -v uv >/dev/null 2>&1; then
        uv venv --python 3.12 "${VENV_DIR}"
        uv pip install --python "${VENV_DIR}/bin/python" -r "${REPO_ROOT}/requirements.txt" pyinstaller
    else
        python3 -m venv "${VENV_DIR}"
        "${VENV_DIR}/bin/pip" install --upgrade pip
        "${VENV_DIR}/bin/pip" install -r "${REPO_ROOT}/requirements.txt" pyinstaller
    fi

    rm -rf "${REPO_ROOT}/build/linux" "${REPO_ROOT}/dist/linux"
    "${VENV_DIR}/bin/python" -m PyInstaller \
        --noconfirm \
        --clean \
        --onefile \
        --windowed \
        --distpath "${REPO_ROOT}/dist/linux" \
        --workpath "${REPO_ROOT}/build/linux" \
        --specpath "${REPO_ROOT}/build/linux" \
        --name DataPrep-linux-x86_64 \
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
        --add-data "${REPO_ROOT}/docs/GUI_HELP.md:docs" \
        "${REPO_ROOT}/dataprep/desktop/main.py"

    cp -f "${REPO_ROOT}/dist/linux/DataPrep-linux-x86_64" "${OUTPUT_BIN}"
    chmod +x "${OUTPUT_BIN}"
    echo "Build succeeded: ${OUTPUT_BIN}"
    exit 0
fi

echo "=== Building Linux standalone executable inside Debian 12 Docker (glibc 2.36) ==="
BASE_IMAGE="${DATAPREP_LINUX_DOCKER_IMAGE:-python:3.12-slim-bookworm}"
PIP_INDEX_ARGS=""
if [[ -n "${PIP_INDEX_URL:-}" ]]; then
    PIP_INDEX_ARGS="-i ${PIP_INDEX_URL}"
fi

PIP_CACHE_DIR="${DATAPREP_PIP_CACHE_DIR:-/tmp/dataprep-pip-cache}"
mkdir -p "${PIP_CACHE_DIR}"

docker run --rm -i \
    -e HOST_UID="$(id -u)" \
    -e HOST_GID="$(id -g)" \
    -e PIP_INDEX_ARGS="${PIP_INDEX_ARGS}" \
    -v "${REPO_ROOT}:/src" \
    -v "${PIP_CACHE_DIR}:/root/.cache/pip" \
    -w /src \
    "${BASE_IMAGE}" \
    bash -s <<'DOCKER_EOF'
set -euo pipefail
apt-get update
apt-get install -y --no-install-recommends \
    binutils \
    libgl1 \
    libegl1 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxkbcommon-x11-0 \
    libxcb-cursor0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-randr0 \
    libxcb-render-util0 \
    libxcb-shape0 \
    libxcb-xinerama0 \
    libxcb-xfixes0 \
    libfontconfig1 \
    libfreetype6 \
    libglib2.0-0
rm -rf /var/lib/apt/lists/*
pip install --default-timeout=180 --retries=10 ${PIP_INDEX_ARGS} \
    'numpy>=2.0.0,<3' 'pandas>=2.2.0,<3' 'matplotlib>=3.9.0' 'seaborn>=0.13.0' \
    'openpyxl>=3.1.0' 'PySide6-Essentials>=6.7.0' pyinstaller
rm -rf /tmp/dp-build /tmp/dp-dist
python -m PyInstaller.utils.cliutils.makespec \
    --onefile \
    --windowed \
    --specpath /tmp/dp-build \
    --name DataPrep-linux-x86_64 \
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
    --add-data '/src/docs/GUI_HELP.md:docs' \
    /src/dataprep/desktop/main.py
python - <<'PY_EOF'
from pathlib import Path
spec = Path('/tmp/dp-build/DataPrep-linux-x86_64.spec')
txt = spec.read_text(encoding='utf-8')
inject = 'a.binaries = [b for b in a.binaries if not b[0].startswith("libfontconfig")]\npyz = PYZ('
assert 'pyz = PYZ(' in txt
spec.write_text(txt.replace('pyz = PYZ(', inject, 1), encoding='utf-8')
PY_EOF
python -m PyInstaller \
    --noconfirm \
    --clean \
    --distpath /tmp/dp-dist \
    --workpath /tmp/dp-build \
    /tmp/dp-build/DataPrep-linux-x86_64.spec
cp -f /tmp/dp-dist/DataPrep-linux-x86_64 /src/releases/DataPrep-linux-x86_64
chmod +x /src/releases/DataPrep-linux-x86_64
chown "${HOST_UID}:${HOST_GID}" /src/releases/DataPrep-linux-x86_64
DOCKER_EOF

ls -lh "${OUTPUT_BIN}"
echo "Build succeeded: ${OUTPUT_BIN}"
