#!/usr/bin/env bash
set -euo pipefail
installer="$(dirname "$0")/install-linux.sh"
wheel=${1:?Informe o wheel da alfa}
[[ $(sha256sum "$wheel" | cut -d' ' -f1) == "$(sed -n 's/^digest=//p' "$installer")" ]]
cat "$installer"
echo __OHAI_PAYLOAD__
base64 "$wheel"
