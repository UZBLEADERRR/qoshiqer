#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE_DIR="$ROOT/vendor/ACE-Step-1.5"

if [[ "$(uname -s)" != "Darwin" || "$(uname -m)" != "arm64" ]]; then
  echo "This setup script is for Apple Silicon Macs (M1/M2/M3/M4)."
  exit 1
fi

if ! command -v git >/dev/null 2>&1; then
  echo "Git is required. Install Xcode Command Line Tools with: xcode-select --install"
  exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required. Install it with: curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

mkdir -p "$ROOT/vendor"
if [[ ! -d "$ENGINE_DIR/.git" ]]; then
  git clone https://github.com/ACE-Step/ACE-Step-1.5.git "$ENGINE_DIR"
else
  echo "ACE-Step repository already exists: $ENGINE_DIR"
fi

cd "$ENGINE_DIR"
uv sync

echo
echo "ACE-Step 1.5 dependencies are installed."
echo "Next run: ./run_acestep_macos.sh"
echo "The first launch may download model weights (several GB)."
