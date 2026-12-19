#!/usr/bin/env bash
# Compile website benchmark data and serve the site locally.
# Usage: ./scripts/website.sh [port]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
WEBSITE="$ROOT/website"
PORT="${1:-8000}"

python3 "$WEBSITE/compile.py"
echo "Serving $WEBSITE at http://localhost:$PORT"
exec python3 -m http.server "$PORT" --directory "$WEBSITE"
