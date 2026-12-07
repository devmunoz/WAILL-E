#!/usr/bin/env sh

set -eu

SCRIPT_DIR=$(
  CDPATH= cd -- "$(dirname "$0")" && pwd
)
REPO_ROOT=$(
  CDPATH= cd -- "$SCRIPT_DIR/.." && pwd
)

TMP_DIR=$(mktemp -d)
cleanup() {
  if [ -n "${TMP_DIR:-}" ] && [ -d "$TMP_DIR" ]; then
    rm -rf -- "$TMP_DIR"
  fi
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

echo "1. Checking docs, links, skill inventory, and size budgets..."

python3 - "$REPO_ROOT" <<'PY'
import pathlib, re, sys

root = pathlib.Path(sys.argv[1])
skills_dir = root / ".agents" / "skills"

actual_skills = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
expected_skills = ["caveman", "grilling", "tdd"]
if actual_skills != expected_skills:
    sys.exit(f"Expected skills {expected_skills}, got {actual_skills}")

md_files = [root / "WAILL-E.md"] + [skills_dir / s / "SKILL.md" for s in expected_skills]
link_re = re.compile(r"\[[^\]]+\]\(([^)#]+\.md)\)")
forbidden = [
    "disable-model-invocation",
    "Skill tool",
    "code-review",
    "ultracave",
    "megacave",
    "/caveman-compress",
    "ask_question",
    "grill-me",
    "codebase-design",
]

for md in md_files:
    text = md.read_text(encoding="utf-8")
    for target in link_re.findall(text):
        if target.startswith(("http://", "https://")):
            continue
        resolved = (md.parent / target).resolve()
        if not resolved.is_file():
            sys.exit(f"Broken link in {md}: {target} -> {resolved}")
    for token in forbidden:
        if token in text:
            sys.exit(f"Forbidden token '{token}' found in {md}")

waill_e_lines = len((root / "WAILL-E.md").read_text(encoding="utf-8").splitlines())
if waill_e_lines > 60:
    sys.exit(f"WAILL-E.md exceeds 60-line budget ({waill_e_lines} lines)")

skill_lines = sum(
    len((skills_dir / s / "SKILL.md").read_text(encoding="utf-8").splitlines())
    for s in expected_skills
)
if skill_lines > 160:
    sys.exit(f"Skills exceed 160-line budget ({skill_lines} lines)")

print(f"   OK (WAILL-E.md: {waill_e_lines} lines, skills total: {skill_lines} lines)")
PY

echo "2. Checking build-release-package.sh..."
DIST_DIR="$TMP_DIR/dist"
"$REPO_ROOT/scripts/build-release-package.sh" "$DIST_DIR" >/dev/null
ARCHIVE="$DIST_DIR/waill-e-package.tar.gz"
CHECKSUM="$DIST_DIR/waill-e-package.tar.gz.sha256"

[ -f "$ARCHIVE" ] || fail "Archive missing"
[ -f "$CHECKSUM" ] || fail "Checksum missing"

EXPECTED_HASH=$(awk '{print $1; exit}' "$CHECKSUM")
if command -v sha256sum >/dev/null 2>&1; then
  ACTUAL_HASH=$(sha256sum -- "$ARCHIVE" | awk '{print $1}')
else
  ACTUAL_HASH=$(shasum -a 256 -- "$ARCHIVE" | awk '{print $1}')
fi
[ "$EXPECTED_HASH" = "$ACTUAL_HASH" ] || fail "Built archive checksum mismatch"

TAR_LIST=$(tar -tzf "$ARCHIVE")
for req in "WAILL-E.md" ".agents/skills/caveman/SKILL.md" ".agents/skills/grilling/SKILL.md" ".agents/skills/tdd/SKILL.md"; do
  printf '%s\n' "$TAR_LIST" | grep -Fq "$req" || fail "Archive missing $req"
done
if printf '%s\n' "$TAR_LIST" | grep -Eq '(\.DS_Store|(^|/)\._|tests/|evals/)'; then
  fail "Archive contains unwanted macOS metadata, tests/, or evals/"
fi

echo "3. Checking install.sh idempotency, symlink safety, custom skills, and checksum..."
ARCHIVE_URL="file://$ARCHIVE"
CHECKSUM_URL="file://$CHECKSUM"

# 3a. Fresh install + idempotent re-run
FRESH="$TMP_DIR/fresh"
mkdir -p "$FRESH"
WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="$CHECKSUM_URL" "$REPO_ROOT/install.sh" "$FRESH" >/dev/null
[ -f "$FRESH/WAILL-E.md" ] || fail "Fresh install missing WAILL-E.md"
[ -f "$FRESH/AGENTS.md" ] || fail "Fresh install missing AGENTS.md"
[ "$(wc -l < "$FRESH/AGENTS.md" | tr -d ' ')" -eq 1 ] || fail "Fresh AGENTS.md should be 1 line"

WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="$CHECKSUM_URL" "$REPO_ROOT/install.sh" "$FRESH" >/dev/null
[ "$(wc -l < "$FRESH/AGENTS.md" | tr -d ' ')" -eq 1 ] || fail "Re-run duplicated AGENTS.md content"

# 3b. Custom AGENTS.md + custom skill preservation
CUSTOM="$TMP_DIR/custom"
mkdir -p "$CUSTOM/.agents/skills/my-custom"
printf '# My Project\n' > "$CUSTOM/AGENTS.md"
printf '# Custom skill\n' > "$CUSTOM/.agents/skills/my-custom/SKILL.md"

WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="$CHECKSUM_URL" "$REPO_ROOT/install.sh" "$CUSTOM" >/dev/null
grep -Fq "# My Project" "$CUSTOM/AGENTS.md" || fail "Custom AGENTS.md header lost"
[ "$(grep -c "WAILL-E.md" "$CUSTOM/AGENTS.md")" -eq 1 ] || fail "Expected 1 WAILL-E.md link in custom AGENTS.md"
[ -f "$CUSTOM/.agents/skills/my-custom/SKILL.md" ] || fail "Custom skill was deleted on install"

WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="$CHECKSUM_URL" "$REPO_ROOT/install.sh" "$CUSTOM" >/dev/null
[ "$(grep -c "WAILL-E.md" "$CUSTOM/AGENTS.md")" -eq 1 ] || fail "Re-run duplicated WAILL-E.md link in custom AGENTS.md"

# 3c. Symlink AGENTS.md -> WAILL-E.md safety
SYMLINK_DIR="$TMP_DIR/symlink"
mkdir -p "$SYMLINK_DIR"
printf 'old\n' > "$SYMLINK_DIR/WAILL-E.md"
ln -s "WAILL-E.md" "$SYMLINK_DIR/AGENTS.md"
WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="$CHECKSUM_URL" "$REPO_ROOT/install.sh" "$SYMLINK_DIR" >/dev/null
[ -L "$SYMLINK_DIR/AGENTS.md" ] || fail "AGENTS.md symlink was replaced"
if grep -Fq "See [WAILL-E.md](WAILL-E.md)." "$SYMLINK_DIR/WAILL-E.md"; then
  fail "Symlink caused WAILL-E.md to self-append"
fi

# 3d. Tampered checksum fails cleanly
BAD_CS="$TMP_DIR/bad.sha256"
printf '0000000000000000000000000000000000000000000000000000000000000000  waill-e-package.tar.gz\n' > "$BAD_CS"
TAMPERED="$TMP_DIR/tampered"
mkdir -p "$TAMPERED"
if WAILLE_RELEASE_URL="$ARCHIVE_URL" WAILLE_CHECKSUM_URL="file://$BAD_CS" "$REPO_ROOT/install.sh" "$TAMPERED" >/dev/null 2>&1; then
  fail "Tampered checksum should have failed"
fi
[ ! -e "$TAMPERED/WAILL-E.md" ] || fail "Failed checksum still wrote WAILL-E.md"

echo "4. Checking release-package.yml syntax..."
python3 - "$REPO_ROOT/.github/workflows/release-package.yml" <<'PY'
import pathlib, sys
wf = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
try:
    import yaml
    yaml.safe_load(wf)
except ImportError:
    pass
assert "target_commitish:" in wf, "Missing target_commitish"
assert "concurrency:" in wf, "Missing concurrency"
assert "./tests/smoke.sh" in wf, "Missing smoke test step"
PY

echo "5. Checking eval runner unit tests and cases dry-run..."
python3 -m unittest discover -s "$REPO_ROOT/tests" -q
python3 "$REPO_ROOT/evals/run.py" --dry-run >/dev/null

echo "ALL SMOKE CHECKS PASSED"
