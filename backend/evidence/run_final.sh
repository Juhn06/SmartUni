#!/usr/bin/env bash
set -u
cd "$(dirname "$0")"
PY=../../.venv/Scripts/python.exe
export PYTHONIOENCODING=utf-8
export EVIDENCE_OUT=../../docs/minh_chung_final
: "${EVIDENCE_DB:?Cần đặt EVIDENCE_DB (bản sao CSDL)}"
: "${CHROMA_DIR:?Cần đặt CHROMA_DIR (thư mục Chroma của môi trường thử)}"
LOG="$EVIDENCE_OUT/run_final.log"
mkdir -p "$EVIDENCE_OUT"
: > "$LOG"
step() {
  echo "=== $1 $(date '+%H:%M:%S')" | tee -a "$LOG"
  shift
  "$@" >> "$LOG" 2>&1
  echo "--- exit $? $(date '+%H:%M:%S')" | tee -a "$LOG"
}
for i in $(seq 1 60); do curl -s -o /dev/null -m 2 http://127.0.0.1:8037/login && break; sleep 1; done
"$PY" fixtures.py >> "$LOG" 2>&1
step "holdout 50" env UNIBOT_CASES=unibot_final_holdout.json UNIBOT_RAW=08_student_final_holdout_raw.json UNIBOT_FINAL=08_student_final_holdout.json UNIBOT_REVIEW=unibot_holdout_review.json "$PY" unibot_eval.py
step "old 50 regression" env UNIBOT_RAW=07_old50_regression_raw.json UNIBOT_FINAL=07_old50_regression.json UNIBOT_REVIEW=unibot_old50_regression_review.json "$PY" unibot_eval.py
step "student 140 regression" "$PY" run_existing.py student_bot
step "admission 44 + lead 15" "$PY" admission_retest.py
step "TN02 routing" "$PY" tn02_routing.py
step "TN03 retrieval" env TN03_SYSTEM=1 TN03_CSV=06_retrieval_retest.csv TN03_JSON=06_retrieval_retest_summary.json "$PY" tn03_retrieval.py
step "TN01 recheck" "$PY" tn01_recheck.py
step "KB lifecycle" env BOT_SYNC=1 "$PY" kb_lifecycle_tests.py
step "RBAC retest" "$PY" rbac_retest.py 02_rbac_retest.csv
step "QR retest" "$PY" qr_tests.py 01_qr_retest.csv
step "journey 26" "$PY" run_existing.py journey
echo "=== DONE $(date '+%H:%M:%S')" | tee -a "$LOG"
