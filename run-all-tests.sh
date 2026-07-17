#!/usr/bin/env bash
set -euo pipefail
"$(dirname "$0")/run-backend-tests.sh"
"$(dirname "$0")/run-frontend-tests.sh"
