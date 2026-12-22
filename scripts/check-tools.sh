#!/usr/bin/env bash
# check-tools.sh - verify the local toolchain for pulse-platform.
# Works in Git Bash (Windows) and WSL (Ubuntu). Only tools expected in the
# detected environment are checked (see "Where each tool lives" in T03).
# Exit code: 0 if everything expected is present, 1 otherwise.

GREEN=$'\033[32m'
RED=$'\033[31m'
BOLD=$'\033[1m'
RESET=$'\033[0m'

if [ -n "${WSL_DISTRO_NAME:-}" ] || grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null; then
  ENV_NAME="WSL (${WSL_DISTRO_NAME:-Linux})"
  EXPECTED="docker kubectl helm terraform aws ansible ansible-lint"
else
  case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) ENV_NAME="Windows (Git Bash)" ;;
    *)                    ENV_NAME="$(uname -s) (generic)" ;;
  esac
  EXPECTED="docker kubectl helm terraform aws gh argocd kind tflint hadolint trivy"
fi

missing=0

# version_of <tool> : prints a one-line version string for the tool
version_of() {
  case "$1" in
    docker)      docker --version 2>/dev/null ;;
    kubectl)     kubectl version --client 2>/dev/null | head -n 1 ;;
    helm)        helm version --short 2>/dev/null ;;
    terraform)   terraform version 2>/dev/null | head -n 1 ;;
    aws)         aws --version 2>/dev/null ;;
    gh)          gh --version 2>/dev/null | head -n 1 ;;
    argocd)      argocd version --client 2>/dev/null | head -n 1 ;;
    kind)        kind version 2>/dev/null ;;
    tflint)      tflint --version 2>/dev/null | head -n 1 ;;
    hadolint)    hadolint --version 2>/dev/null | head -n 1 ;;
    trivy)       trivy --version 2>/dev/null | head -n 1 ;;
    ansible)     ansible --version 2>/dev/null | head -n 1 ;;
    ansible-lint) ansible-lint --version 2>/dev/null | head -n 1 ;;
    *)           "$1" --version 2>/dev/null | head -n 1 ;;
  esac
}

report() {
  # report <name> <ok|missing> <detail>
  if [ "$2" = "ok" ]; then
    printf '  %s✓%s %-13s %s\n' "$GREEN" "$RESET" "$1" "$3"
  else
    printf '  %s✗%s %-13s %s\n' "$RED" "$RESET" "$1" "$3"
    missing=$((missing + 1))
  fi
}

printf '%sLocal toolchain check%s - environment: %s\n' "$BOLD" "$RESET" "$ENV_NAME"

for tool in $EXPECTED; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    report "$tool" missing "not found in PATH"
    continue
  fi
  ver="$(version_of "$tool")"
  [ -n "$ver" ] || ver="(installed, version unknown)"

  # docker is only usable when the daemon is reachable (Docker Desktop WSL integration)
  if [ "$tool" = "docker" ] && ! docker info >/dev/null 2>&1; then
    report "$tool" missing "CLI present but daemon unreachable - enable Docker Desktop > Settings > Resources > WSL Integration for this distro"
    continue
  fi

  report "$tool" ok "$ver"
done

echo
if [ "$missing" -eq 0 ]; then
  printf '%sAll expected tools present.%s\n' "$GREEN" "$RESET"
  exit 0
else
  printf '%s%d expected tool(s) missing or unusable.%s\n' "$RED" "$missing" "$RESET"
  exit 1
fi
