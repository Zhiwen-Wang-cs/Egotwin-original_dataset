#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-${PROJECT_ROOT}/output/agentvista-sage}"

python3 "${PROJECT_ROOT}/run/infer.py" \
  --output-dir "${OUTPUT_DIR}" \
  --skip-completed \
  "$@"
