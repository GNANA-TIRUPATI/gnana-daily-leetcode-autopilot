#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOLUTION_DIR="$ROOT/solutions"
REPORT_DIR="$ROOT/reports"
REPORT_FILE="$REPORT_DIR/java-validation-$(date -u +%Y-%m-%dT%H-%M-%SZ).txt"

mkdir -p "$REPORT_DIR"
exec > >(tee "$REPORT_FILE") 2>&1

echo "GNANA Daily LeetCode Autopilot — Java validation"
echo "UTC time: $(date -u --iso-8601=seconds)"
echo "Java version:"
java -version 2>&1
echo

mapfile -t JAVA_FILES < <(find "$SOLUTION_DIR" -maxdepth 1 -type f -name '*.java' | sort)

if [[ ${#JAVA_FILES[@]} -eq 0 ]]; then
  echo "No Java solution files found. Add standalone Java files to solutions/."
  exit 0
fi

FAILED=0
for file in "${JAVA_FILES[@]}"; do
  echo "========================================"
  echo "Checking: ${file#$ROOT/}"
  BUILD_DIR="$(mktemp -d)"
  if javac -encoding UTF-8 -d "$BUILD_DIR" "$file"; then
    CLASS_NAME="$(basename "$file" .java)"
    if grep -Eq 'static[[:space:]]+void[[:space:]]+main[[:space:]]*\(' "$file"; then
      if java -cp "$BUILD_DIR" "$CLASS_NAME"; then
        echo "PASS: compile and run"
      else
        echo "FAIL: runtime test"
        FAILED=1
      fi
    else
      echo "COMPILE PASS; no main method, so runtime tests were skipped."
    fi
  else
    echo "FAIL: compilation"
    FAILED=1
  fi
  rm -rf "$BUILD_DIR"
done

echo
if [[ "$FAILED" -ne 0 ]]; then
  echo "Validation completed with failures."
  exit 1
fi
echo "Validation completed successfully."
