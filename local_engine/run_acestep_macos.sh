#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE_DIR="$ROOT/vendor/ACE-Step-1.5"

if [[ ! -d "$ENGINE_DIR" ]]; then
  echo "ACE-Step is not installed. Run ./setup_acestep_macos.sh first."
  exit 1
fi

cd "$ENGINE_DIR"
export ACESTEP_LM_BACKEND="${ACESTEP_LM_BACKEND:-mlx}"
export ACESTEP_LM_MODEL_PATH="${ACESTEP_LM_MODEL_PATH:-acestep-5Hz-lm-0.6B}"
export ACESTEP_CONFIG_PATH="${ACESTEP_CONFIG_PATH:-acestep-v15-turbo}"
export ACESTEP_API_HOST="127.0.0.1"
export ACESTEP_API_PORT="8001"
export TOKENIZERS_PARALLELISM="false"

echo "Starting ACE-Step API on http://127.0.0.1:8001"
echo "Model downloads may start on first launch."
uv run acestep-api
