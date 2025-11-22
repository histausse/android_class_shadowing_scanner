#!/usr/bin/bash

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
source "${SCRIPT_DIR}/setup.sh"

if [ -f "${DB}" ]; then
    rm -r "${DB}"
fi

"${VENV}/bin/collect-scan" \
    --dir "${OUT_SCAN}" \
    --db "${DB}" \
    --androzoo-list "${ANDROZOO_LASTEST}"
