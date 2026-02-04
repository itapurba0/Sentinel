#!/usr/bin/env bash
# Ensure directories and files have safe ownership/permissions for Sentinel.
set -euo pipefail
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_PATH="${BASE_DIR}/logs/sentinel_alerts.log"
MODELDIR="${BASE_DIR}/models"
CONFIG="${BASE_DIR}/config/config.yaml"
USER_NAME="sentinel"

mkdir -p "$(dirname "${LOG_PATH}")" "${MODELDIR}"
touch "${LOG_PATH}"
if ! id "${USER_NAME}" >/dev/null 2>&1; then
  echo "User ${USER_NAME} does not exist; please create it." >&2
  exit 1
fi

chown "${USER_NAME}" "${LOG_PATH}"
chown -R "${USER_NAME}" "${MODELDIR}"
chown "${USER_NAME}" "${CONFIG}"
chmod 640 "${CONFIG}"
chmod 640 "${LOG_PATH}"
chmod 750 "${MODELDIR}"

