#!/usr/bin/env sh

set -eu

SCRIPT_DIR=$(
  CDPATH= cd -- "$(dirname "$0")" && pwd
)
REPO_ROOT=$(
  CDPATH= cd -- "$SCRIPT_DIR/.." && pwd
)

OUTPUT_DIR=${1:-"$REPO_ROOT/dist"}
ASSET_NAME="waill-e-package.tar.gz"
ARCHIVE_PATH="$OUTPUT_DIR/$ASSET_NAME"
CHECKSUM_PATH="${ARCHIVE_PATH}.sha256"

if [ ! -f "$REPO_ROOT/WAILL-E.md" ]; then
  echo "Error: missing $REPO_ROOT/WAILL-E.md" >&2
  exit 1
fi

if [ ! -d "$REPO_ROOT/.agents/skills" ]; then
  echo "Error: missing $REPO_ROOT/.agents/skills" >&2
  exit 1
fi

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum -- "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 -- "$1" | awk '{print $1}'
  else
    echo "Error: sha256sum or shasum is required" >&2
    exit 1
  fi
}

mkdir -p -- "$OUTPUT_DIR"

COPYFILE_DISABLE=1 tar --exclude='.DS_Store' --exclude='._*' -czf "$ARCHIVE_PATH" -C "$REPO_ROOT" WAILL-E.md .agents
HASH=$(sha256_file "$ARCHIVE_PATH")
printf '%s  %s\n' "$HASH" "$ASSET_NAME" > "$CHECKSUM_PATH"

echo "Built release package: $ARCHIVE_PATH"
echo "Built checksum: $CHECKSUM_PATH"
