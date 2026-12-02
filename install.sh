#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${HERMES_SKILLS_REPO:-https://github.com/KedaiVPN/hermes-project-skills.git}"
BRANCH="${HERMES_SKILLS_BRANCH:-main}"
HERMES_BASE="${HERMES_HOME:-$HOME/.hermes}"
TARGET_DIR="${HERMES_BASE}/skills"
CATEGORY=""
TARGETS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --category)
      CATEGORY="${2:-}"
      shift 2
      ;;
    --target)
      TARGET_DIR="${2:-}"
      shift 2
      ;;
    -h|--help)
      cat <<'EOF'
Usage: install.sh [OPTIONS] [SKILL_NAME ...]

Install Hermes Agent skills from KedaiVPN/hermes-project-skills into $HERMES_HOME/skills.

Options:
  --category <name>   Install into a category subfolder under skills/ (e.g. software-development)
  --target <dir>      Override target skills directory (default: ${HERMES_HOME:-$HOME/.hermes}/skills)
  -h, --help          Show this help message
EOF
      exit 0
      ;;
    *)
      TARGETS+=("$1")
      shift
      ;;
  esac
done

if [[ -n "$CATEGORY" ]]; then
  DEST_ROOT="${TARGET_DIR}/${CATEGORY}"
else
  DEST_ROOT="${TARGET_DIR}"
fi

SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  CANDIDATE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  if [[ -d "${CANDIDATE_DIR}/skills" ]]; then
    SCRIPT_DIR="$CANDIDATE_DIR"
  fi
fi

TMP_DIR=""
cleanup() {
  if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT

if [[ -z "$SCRIPT_DIR" ]]; then
  command -v git >/dev/null 2>&1 || { echo "Error: git is required." >&2; exit 1; }
  TMP_DIR="$(mktemp -d)"
  echo "Cloning ${REPO_URL} (${BRANCH})..."
  git clone --depth 1 --branch "$BRANCH" "$REPO_URL" "${TMP_DIR}/repo" >/dev/null 2>&1
  SRC_SKILLS="${TMP_DIR}/repo/skills"
else
  SRC_SKILLS="${SCRIPT_DIR}/skills"
fi

mkdir -p "$DEST_ROOT"

if [[ ${#TARGETS[@]} -eq 0 ]]; then
  for d in "${SRC_SKILLS}"/*; do
    [[ -d "$d" && -f "${d}/SKILL.md" ]] && TARGETS+=("$(basename "$d")")
  done
fi

installed=0
for name in "${TARGETS[@]}"; do
  src="${SRC_SKILLS}/${name}"
  if [[ ! -d "$src" || ! -f "${src}/SKILL.md" ]]; then
    echo "Warning: skill '${name}' not found, skipping." >&2
    continue
  fi
  rm -rf "${DEST_ROOT:?}/${name}"
  cp -R "$src" "${DEST_ROOT}/${name}"
  echo "Installed: ${name} -> ${DEST_ROOT}/${name}"
  installed=$((installed + 1))
done

echo "Done. ${installed} skill(s) installed to ${DEST_ROOT}."
echo "Start a new Hermes session (or run 'hermes skills list') to load the updated skills."
