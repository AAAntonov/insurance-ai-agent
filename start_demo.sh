#!/usr/bin/env bash
set -euo pipefail
DIR="$(dirname "$0")"
"$DIR/start_backend.sh" &
sleep 3
"$DIR/start_frontend.sh" &
