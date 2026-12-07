#!/usr/bin/env sh

set -eu

usage() {
  cat <<'EOF'
Usage:
  ./install.sh [target-project-path]
  curl -fsSL https://raw.githubusercontent.com/devmunoz/WAILL-E/main/install.sh | sh
  curl -fsSL https://raw.githubusercontent.com/devmunoz/WAILL-E/main/install.sh | sh -s -- /path/to/your/project

Environment variables:
  WAILLE_VERSION       Release tag to install (default: latest)
  WAILLE_RELEASE_URL   Override archive download URL
  WAILLE_CHECKSUM_URL  Override sha256 checksum URL (default: <release-url>.sha256)
EOF
}

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  usage
  exit 0
fi

if [ "$#" -gt 1 ]; then
  echo "Error: expected at most one target directory argument" >&2
  usage >&2
  exit 1
fi

for cmd in curl tar; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: required command not found: $cmd" >&2
    exit 1
  fi
done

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

REPO_OWNER="devmunoz"
REPO_NAME="WAILL-E"
ASSET_NAME="waill-e-package.tar.gz"
VERSION="${WAILLE_VERSION:-latest}"

if [ "$VERSION" = "latest" ]; then
  RELEASE_URL_DEFAULT="https://github.com/${REPO_OWNER}/${REPO_NAME}/releases/latest/download/${ASSET_NAME}"
else
  RELEASE_URL_DEFAULT="https://github.com/${REPO_OWNER}/${REPO_NAME}/releases/download/${VERSION}/${ASSET_NAME}"
fi

RELEASE_URL="${WAILLE_RELEASE_URL:-$RELEASE_URL_DEFAULT}"
CHECKSUM_URL="${WAILLE_CHECKSUM_URL:-${RELEASE_URL}.sha256}"

RAW_TARGET=${1:-"$PWD"}
if [ ! -d "$RAW_TARGET" ]; then
  echo "Error: target directory does not exist: $RAW_TARGET" >&2
  exit 1
fi
TARGET_DIR=$(CDPATH= cd -- "$RAW_TARGET" && pwd)

TMP_DIR=$(mktemp -d)
cleanup() {
  if [ -n "${TMP_DIR:-}" ] && [ -d "$TMP_DIR" ]; then
    rm -rf -- "$TMP_DIR"
  fi
}
trap cleanup EXIT

ARCHIVE_PATH="$TMP_DIR/$ASSET_NAME"
CHECKSUM_PATH="$TMP_DIR/${ASSET_NAME}.sha256"
EXTRACT_DIR="$TMP_DIR/extracted"
mkdir -p -- "$EXTRACT_DIR"

echo "Downloading WAILL-E package (${VERSION})..."
curl -fsSL "$RELEASE_URL" -o "$ARCHIVE_PATH"
curl -fsSL "$CHECKSUM_URL" -o "$CHECKSUM_PATH"

EXPECTED_HASH=$(awk '{print $1; exit}' "$CHECKSUM_PATH")
ACTUAL_HASH=$(sha256_file "$ARCHIVE_PATH")
if [ -z "$EXPECTED_HASH" ] || [ "$EXPECTED_HASH" != "$ACTUAL_HASH" ]; then
  echo "Error: checksum verification failed" >&2
  exit 1
fi

if tar -tzf "$ARCHIVE_PATH" | awk '
  /^\// { exit 1 }
  /(^|\/)\.\.(\/|$)/ { exit 1 }
'; then
  :
else
  echo "Error: unsafe path detected in archive" >&2
  exit 1
fi

echo "Extracting package..."
tar -xzf "$ARCHIVE_PATH" -C "$EXTRACT_DIR"

if [ ! -f "$EXTRACT_DIR/WAILL-E.md" ]; then
  echo "Error: package does not contain WAILL-E.md" >&2
  exit 1
fi

if [ ! -d "$EXTRACT_DIR/.agents/skills" ]; then
  echo "Error: package does not contain .agents/skills directory" >&2
  exit 1
fi

cp -- "$EXTRACT_DIR/WAILL-E.md" "$TARGET_DIR/WAILL-E.md"

AGENTS_PATH="$TARGET_DIR/AGENTS.md"
if [ -L "$AGENTS_PATH" ]; then
  echo "Copied WAILL-E.md (left AGENTS.md symlink untouched)."
elif [ ! -e "$AGENTS_PATH" ]; then
  printf 'See [WAILL-E.md](WAILL-E.md).\n' > "$AGENTS_PATH"
  echo "Copied WAILL-E.md and created AGENTS.md pointer."
else
  if ! grep -Fq "WAILL-E.md" "$AGENTS_PATH"; then
    printf '\nSee [WAILL-E.md](WAILL-E.md).\n' >> "$AGENTS_PATH"
    echo "Copied WAILL-E.md and added reference to AGENTS.md."
  else
    echo "Updated WAILL-E.md (AGENTS.md already references it)."
  fi
  if grep -Fq "Repository Guardrails & WAILL-E Guidelines" "$AGENTS_PATH"; then
    echo "Warning: AGENTS.md contains legacy inline WAILL-E rules; you can replace it with: See [WAILL-E.md](WAILL-E.md)." >&2
  fi
fi

mkdir -p -- "$TARGET_DIR/.agents/skills"
for skill_dir in "$EXTRACT_DIR/.agents/skills"/*; do
  [ -d "$skill_dir" ] || continue
  skill_name=$(basename -- "$skill_dir")
  rm -rf -- "$TARGET_DIR/.agents/skills/$skill_name"
  cp -R -- "$skill_dir" "$TARGET_DIR/.agents/skills/$skill_name"
done

if [ -f "$TARGET_DIR/.gitignore" ] && ! grep -Fq ".waill-e" "$TARGET_DIR/.gitignore"; then
  echo "Tip: add .waill-e/ to .gitignore to keep slice state untracked."
fi

echo "Updated WAILL-E skills in: $TARGET_DIR/.agents/skills"
echo "WAILL-E installation completed in: $TARGET_DIR"
