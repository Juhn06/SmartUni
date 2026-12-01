# Cấu hình và điều kiện thực nghiệm

Đợt kiểm thử bổ sung ngày 01/12/2026.

## Phần cứng và hệ điều hành

| Mục | Giá trị |
|---|---|
| CPU | Intel Core i7-1165G7 (thế hệ 11), 2,80 GHz, 4 nhân 8 luồng |
| RAM | 19,7 GB |
| GPU | Intel Iris Xe Graphics (đồ họa tích hợp, không có GPU rời; mô hình chạy trên CPU) |
| Hệ điều hành | Windows 11 Home Single Language, phiên bản 10.0.26300 |
| Chế độ điện | Power scheme "best" |
| Nguồn điện | QR, RBAC, bộ 50 câu UniBot, TN02, TN03 và phần đầu TN01 chạy khi **dùng pin** (Win32_Battery BatteryStatus = 1, còn 6% lúc 04:59). Máy được cắm sạc khoảng 05:15 (BatteryStatus = 2). Các phép đo thời gian chạy sau đó ghi rõ trong từng tệp. Báo cáo trước đã ghi nhận chạy pin làm mô hình chậm hơn nhiều, nên thời gian của bộ 50 câu chỉ dùng tham khảo. |
| RAM khi mô hình đã nạp | `unibot-hv2-q4`: 2,2 GB theo `ollama ps` (tiến trình llama-server 2.194 MB working set), 100% CPU, context 4096; `nomic-embed-text`: 389 MB. Đo lúc 05:16 trong khi TN01 đang chạy. |

## Phần mềm

| Mục | Phiên bản |
|---|---|
| Python | 3.10.11 (virtualenv `.venv`) |
| Flask | 3.1.3 |
| openai (client tương thích OpenAI) | 3.60.0 |
| chromadb | 1.5.9 |
| requests | 2.34.2 |
| Playwright (Python) | 1.65.2; trình duyệt Microsoft Edge (channel msedge) cho QR02 |
| Ollama | 0.40.18 |

## Mô hình

| Vai trò | Tên trong Ollama | Kích thước | Lượng tử hóa | Dung lượng |
|---|---|---|---|---|
| UniBot học viên (`STUDENT_CHAT_MODEL`) | `unibot-hv2-q4` (Qwen2.5-3B-Instruct + LoRA vòng 2) | 3,1B | Q4_K_M | 1,93 GB |
| UniBot tuyển sinh (`CHAT_MODEL`), mô hình gốc để so sánh | `qwen2.5:3b` | 3,1B | Q4_K_M | 1,93 GB |
| Nhúng vector | `nomic-embed-text` | 137M | F16 | 0,27 GB |

Tham số gọi mô hình: temperature 0, max_tokens 350, không gửi lịch sử hội thoại (`BOT_LLM_HISTORY` không áp dụng cho bot học viên), `BOT_LLM_HITS=3`.

Cấu hình huấn luyện LoRA vòng 2 (lấy từ `adapter_config.json` trong `training/unibot-lora-v2.zip` và mã notebook): mô hình gốc `unsloth/Qwen2.5-3B-Instruct`, PEFT 0.21.2, r = 32, alpha = 32, dropout 0, target q/k/v/o/gate/up/down_proj, batch 2 × tích lũy 4, learning rate 2e-4, seed 7, bf16 khi GPU hỗ trợ. GPU huấn luyện theo báo cáo cũ là Google Colab L4; không có log huấn luyện gốc được lưu trong dự án.

## Mã nguồn và dữ liệu

| Mục | Giá trị |
|---|---|
| Commit | `a9d64ec` (main). Mã bot (`student_bot.py`, `student_bot_lang.py`, `admission_bot.py`) khớp commit, không có thay đổi chưa commit. Thay đổi chưa commit duy nhất: `backend/demo_screenshots.py` (script chụp ảnh, không thuộc hệ thống được kiểm thử). |
| Cơ sở dữ liệu | Bản sao `backend/db/website.db` tạo lúc 04:49 ngày 01/12/2026; mọi kiểm thử ghi vào bản sao, không chạm vào dữ liệu gốc. Script `backend/evidence/fixtures.py` từ chối chạy nếu trỏ vào `backend/db/website.db`. |
| Máy chủ kiểm thử | Backend cổng 8036 (`DB_PATH` = bản sao), frontend cổng 8037 (`API_BASE_URL` = 8036); mã giống hệt bản chạy cổng 8026/8027. |
| Dữ liệu mẫu | Ba hồ sơ `E2eMba`, `E2eMms`, `E2eMscm` (`backend/e2e_personas.py`), ngày tháng tính tương đối theo ngày chạy. Thêm cho kiểm thử: học viên `QrTestHv2` trong lớp MMS E2E 2026 (QR10) và cán bộ `RbacLocked` (RB06), chỉ tồn tại trong bản sao. |
| Bộ 50 câu UniBot | `backend/evidence/unibot_independent_50.json`, SHA-256 `430ba5f626dd8589...` (đầy đủ trong `03_unibot_independent_50.json`), cố định trước khi chạy. |

## Cách chạy lại

```
set EVIDENCE_DB=<đường dẫn bản sao website.db>
cd backend\evidence
python qr_tests.py
python rbac_tests.py
python unibot_eval.py            (chạy) rồi  python unibot_eval.py finalize   (gộp kết quả chấm thủ công)
python tn01_k1k3.py              (đặt STUDENT_CHAT_MODEL và EVIDENCE_SUFFIX để đổi mô hình)
python tn02_routing.py
python tn03_retrieval.py
python run_existing.py journey | student_bot | admission_bot
```

Biến môi trường tùy chọn: `EVIDENCE_WEB` (mặc định http://127.0.0.1:8037), `EVIDENCE_API` (mặc định http://127.0.0.1:8036), `EVIDENCE_OUT`.
