#!/bin/zsh
set -e

cd "$(dirname "$0")"
./.venv/bin/python -m uvicorn main:app --reload
