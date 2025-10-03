#!/usr/bin/env bash
set -euo pipefail

echo "Starting oracle_api.py..."

# Verify python import
python -c "import oracle_api; print('oracle_api imported successfully')"

# Start Uvicorn
exec uvicorn oracle_api:app --host 0.0.0.0 --port 8000
