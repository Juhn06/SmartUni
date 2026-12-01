# Cấu hình và điều kiện thực nghiệm (đợt hoàn thiện)

Ngày chạy: 01/12/2026. Commit mã nguồn được kiểm thử: xem `00_changes.md`.

## Phần cứng và hệ điều hành

| Mục | Giá trị |
|---|---|
| CPU | Intel Core i7-1165G7 (thế hệ 11), 2,80 GHz, 4 nhân 8 luồng |
| RAM | 19,7 GB |
| GPU | Intel Iris Xe (tích hợp); mô hình chạy 100% CPU |
| Hệ điều hành | Windows 11 Home Single Language 10.0.26300 |
| Nguồn điện | **Cắm sạc** trong toàn bộ đợt chạy chốt (Win32_Battery BatteryStatus = 2, pin 100% lúc bắt đầu) |
| Chế độ điện | Power scheme "best" |

## Phần mềm

| Mục | Phiên bản |
|---|---|
| Python | 3.10.11 (`.venv`) |
| Flask | 3.1.3 |
| openai | 3.60.0 |
| chromadb | 1.5.9 |
| requests | 2.34.2 |
| Playwright | 1.65.2 (Microsoft Edge, channel msedge) |
| SQLite | 3.40.1 |
| Ollama | 0.40.18 |

## Mô hình

| Vai trò | Tên | Digest | Lượng tử hóa | Dung lượng |
|---|---|---|---|---|
| UniBot học viên (`STUDENT_CHAT_MODEL`) | `unibot-hv2-q4` (Qwen2.5-3B + LoRA vòng 2) | `d6d4352ff62f` | Q4_K_M | 1,93 GB |
| UniBot tuyển sinh (`CHAT_MODEL`) | `qwen2.5:3b` | `357c53fb659c` | Q4_K_M | 1,93 GB |
| Nhúng vector | `nomic-embed-text` | `0a109f422b47` | F16 | 0,27 GB |

Tham số: temperature 0, max_tokens 350 (học viên) / 600 (tuyển sinh), không gửi lịch sử cho bot học viên, `BOT_LLM_HITS=3`, `BOT_RETRIEVAL=bm25` (mặc định sau TN03). Mô hình q8_0 không còn trên máy nên không đo lại.

## Môi trường kiểm thử

| Mục | Giá trị |
|---|---|
| Cơ sở dữ liệu | Bản sao mới của `backend/db/website.db` tạo 09:44 ngày 01/12/2026 (`website_final.db`); dữ liệu gốc đã sao lưu ở `backend/db/backups/website_before_hoanthien_20261201_0547.db` |
| Chroma | Thư mục riêng của môi trường thử (`CHROMA_DIR`), không dùng chỉ mục của server chính |
| Máy chủ | Backend 127.0.0.1:8036, frontend 127.0.0.1:8037, cùng mã nguồn với cổng 8026/8027 |
| Khóa nội bộ | `INTERNAL_API_SECRET` lấy từ `backend/.env` và `frontend/.env` (không đưa vào minh chứng, không commit) |
| Dữ liệu mẫu | `E2eMba`, `E2eMms`, `E2eMscm` (giả định); bổ sung trong bản sao: `QrTestHv2`, `RbacLocked`, `RbacRevoke` |

## Cách chạy lại

```
set EVIDENCE_DB=<bản sao website.db>
set CHROMA_DIR=<thư mục chroma riêng>
REM backend: DB_PATH=%EVIDENCE_DB% PORT=8036; frontend: API_BASE_URL=http://127.0.0.1:8036 PORT=8037
bash backend/evidence/run_final.sh
python backend/evidence/smoke_test.py before   (khởi động lại backend + frontend)   python backend/evidence/smoke_test.py after
```

Các phép đo thời gian dùng `time.perf_counter()` tại máy khách (HTTP toàn trình) hoặc trong tiến trình (`route()`), ghi rõ trong từng tệp.
