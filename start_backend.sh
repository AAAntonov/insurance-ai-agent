#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/backend"
export DEMO_MODE=true ROUTER_MOCK_MODE=true RETRIEVAL_MOCK_MODE=true
export ANSWER_MOCK_MODE=true CITATION_MOCK_MODE=true QUALITY_MOCK_MODE=true KNOWLEDGE_MOCK_MODE=true
python -m uvicorn app.main:app --reload --port 8000
