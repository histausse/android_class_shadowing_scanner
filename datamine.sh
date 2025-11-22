#!/usr/bin/bash

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
source "${SCRIPT_DIR}/setup.sh"

if [ -f "${OUT_DATAMINE}" ]; then
    rm -r "${OUT_DATAMINE}"
fi

mkdir -p "${OUT_DATAMINE}"

"${VENV}/bin/data-mining" \
    --db "${DB}" \
    --output-check-platform-redef "${OUT_SMALI_CHECK}" \
    --out "${OUT_DATAMINE}"
