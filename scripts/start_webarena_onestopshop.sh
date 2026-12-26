#!/usr/bin/env zsh
# Helper script to launch WebArena's OneStopShop (Adobe Commerce / Magento 2) locally in Docker.
# Uses /Applications/Docker.app/Contents/Resources/bin/docker when docker isn't on default PATH.

set -euo pipefail

DOCKER_BIN="${DOCKER_BIN:-$(command -v docker || echo /Applications/Docker.app/Contents/Resources/bin/docker)}"
PORT="${WEBARENA_PORT:-7770}"
CONTAINER_NAME="shopping"
IMAGE_NAME="shopping_final_0712"

if [[ ! -x "$DOCKER_BIN" ]]; then
  echo "Error: Docker binary not found at $DOCKER_BIN"
  exit 1
fi

if "$DOCKER_BIN" ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
  echo "WebArena OneStopShop container '${CONTAINER_NAME}' is already running on http://localhost:${PORT}"
  exit 0
fi

if ! "$DOCKER_BIN" image inspect "$IMAGE_NAME" >/dev/null 2>&1; then
  cat <<EOF
WebArena OneStopShop image '${IMAGE_NAME}' is not loaded in local Docker yet.
To download and load the official WebArena OneStopShop image:
  1. Download shopping_final_0712.tar from https://github.com/web-arena-x/webarena/tree/main/environment_docker
  2. Load it:
     "$DOCKER_BIN" load --input shopping_final_0712.tar
  3. Re-run this script:
     ./scripts/start_webarena_onestopshop.sh
EOF
  exit 1
fi

"$DOCKER_BIN" run --name "$CONTAINER_NAME" -p "${PORT}:80" -d "$IMAGE_NAME"
"$DOCKER_BIN" exec "$CONTAINER_NAME" /var/www/magento2/bin/magento setup:store-config:set --base-url="http://localhost:${PORT}"
"$DOCKER_BIN" exec "$CONTAINER_NAME" mysql -u magentouser -pMyPassword magentodb -e \
  "UPDATE core_config_data SET value='http://localhost:${PORT}/' WHERE path = 'web/secure/base_url';"
"$DOCKER_BIN" exec "$CONTAINER_NAME" /var/www/magento2/bin/magento cache:flush

echo "WebArena OneStopShop ready at http://localhost:${PORT}"
