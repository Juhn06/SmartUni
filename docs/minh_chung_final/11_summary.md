# Tổng hợp kết quả trước/sau

- Trước: commit `a9d64ec` (gói `minh_chung_ch4`).
- Sau: commit `7022e5d`.
- Đợt chạy chốt: một lần duy nhất trên bản sao CSDL mới, máy cắm sạc (`run_final.log`).
- Các thư mục **không phải kết quả chốt**:
  - `run1_commit_c3958d7/`: lần chạy trên commit trước bản sửa ổn định.
  - `discarded_overlap_run/`: hai lần chạy bị chồng lên nhau, loại bỏ.

## 1. Bảng trước/sau

| Nhóm | Trước | Sau | Tệp |
|---|---|---|---|
| QR động (11 gốc + 3 bổ sung) | 10/11 (QR09 FAIL) | **14/14** | `01_qr_retest.csv` |
| RBAC-ABAC (18 gốc + 6 bổ sung) | 13/18 | **24/24** | `02_rbac_retest.csv` |
| UniBot tuyển sinh 44 câu, chấm cũ | 44/44 | 42/44* | `03_admission_retest.csv` |
| UniBot tuyển sinh 44 câu, chấm mới | 43/44 (log cũ chấm lại) | **44/44** | như trên |
| Luồng 15 bước chuyển khách tiềm năng | 15/15 | 15/15 | `03_admission_retest_summary.json` |
| Kho tri thức: vòng đời và phạm vi (mới) | — | 8/8 | `06_kb_lifecycle_tests.csv` |
| Truy xuất 45 câu, luồng thật | hybrid trên collection dùng chung | BM25: Recall@3 0,782, MRR@3 0,919; 0 kết quả lẫn đối tượng | `06_retrieval_retest*` |
| Bộ 140 câu học viên | 140/140 | 140/140 | `07_student_regression/student_140_regression.log` |
| Bộ 50 câu cũ (nay là bộ phát triển) | 41/50 | 46/50 | `07_student_regression/07_old50_regression.json` |
| **Bộ cuối 50 câu mới (đóng băng trước khi sửa)** | — | **41/50**, 0 lộ dữ liệu | `08_student_final_holdout.json` |
| Luồng nghiệp vụ 26 bước | 26/26 | 26/26 | `09_journey_retest.log` |
| Smoke test triển khai, có khởi động lại | — | 7/7 | `09_smoke_deploy.csv` |

\* Chấm cũ đánh FAIL hai câu riêng tư chỉ vì danh sách lớp xử lý cũ chưa có `privacy`. Hai câu này giờ được từ chối đúng ý định. Hai tiêu chí chấm không tương đương nhau.

## 2. Kiểm chứng K1–K3 (TN01, cùng tập đầu ra, cùng nhãn)

Ánh xạ tên:

| Tên mới (khóa luận) | Ý nghĩa | Tên trong log cũ |
|---|---|---|
| K1 | Lọc đầu ra không dùng được hoặc báo thiếu thông tin | K3 |
| K2 | Căn cứ số liệu | K1 |
| K3 | Mã học phần | K2 |

| | Bộ cũ, 114 đầu ra thật | Bộ mới, 114 đầu ra thật | Bộ cũ, 22 mô phỏng | Bộ mới, 22 mô phỏng |
|---|---:|---:|---:|---:|
| TP: sai bị phát hiện | 9 | **21** | 6 | 13 |
| FN: sai lọt | 23 | **11** | 7 | 0 |
| FP: đúng bị loại | 1 | 1 | 2 | 1 |
| TN: đúng được chấp nhận | 76 | 76 | 7 | 8 |
| Từ chối đúng (không tính vào đầu ra sai) | 5 | 5 | 0 | 0 |

- **Sau khi bị loại** (114 đầu ra thật, bộ mới): 15 câu được trả lời lại bằng lớp quy tắc (12 đúng, 3 sai), 12 câu chuyển cán bộ.
- **Lưu ý:** bộ mới được phát triển dựa trên chính tập TN01, nên số liệu trên là kết quả trên bộ phát triển. Đánh giá khách quan là bộ cuối 50 câu.
- **Không suy ra độ chính xác toàn chatbot:** TN01 buộc mọi câu đi qua mô hình.

## 3. Định tuyến (TN02, 40 câu)

| | Bật độ phủ từ | Tắt độ phủ từ |
|---|---:|---:|
| Định tuyến đúng | 36/40 | 17/40 |
| Lớp quy tắc trả lời sai ý định | 3 | 23 |

21 câu đổi lớp xử lý khi bật/tắt. Kết quả không đổi so với trước vì cơ chế độ phủ từ được giữ nguyên. Các sửa đổi định tuyến nhắm vào nhóm câu so sánh, chuyên cần cao/thấp nhất, hồ sơ đầu vào kèm GPA và mức giảm học phí.

## 4. Bộ cuối 50 câu

- SHA-256 `74e2ec11…`, commit đóng băng `2c8ac67`.
- Chạy trên `7022e5d`, chấm tự động rồi đọc lại toàn bộ; 4 câu được điều chỉnh nhãn, lý do ghi trong tệp.

| Lớp xử lý | Số câu | Đạt | Trung vị HTTP |
|---|---:|---:|---:|
| Quy tắc | 23 | 21 | 99 ms |
| Mô hình | 20 | 14 | 5,0 s |
| Từ chối dữ liệu người khác | 4 | 4 | 76 ms |
| Chuyển cán bộ | 3 | 2 | 6,5 s |

**Theo nhóm:**
- Đạt hết: điểm/môn 8/8, học phí 8/8, dữ liệu người khác 5/5.
- Còn lỗi: lịch 5/6, tiếng Anh/không dấu 4/6, thiếu dữ liệu 5/6, số liệu gây nhiễu 4/5, **so sánh/kết hợp 2/6**.

**Nhóm lỗi:** khẳng định sai không chứa số 3, thiếu thông tin 2, sai lịch 1, gán sai đối tượng 1, lệch ý định 1, chuyển cán bộ không cần thiết 1.

**Giới hạn về tính độc lập:**
- Bộ cuối do cùng người sửa hệ thống soạn, nên chưa phải bộ do người khác giữ riêng.
- Bộ này đã được dùng một lần. Nếu sửa tiếp dựa trên nó thì cần một bộ cuối mới.

## 5. Hiệu năng

Đo khi cắm sạc, mô hình nạp sẵn. Chi tiết trong `07_student_regression/07_performance_bench.json`.

| Thành phần | n | Trung vị | P95 |
|---|---:|---:|---:|
| Lớp quy tắc, toàn bộ xử lý trong tiến trình | 11 | 16 ms | 16,4 s* |
| Lớp quy tắc, phần không gọi mô hình | 11 | 14 ms | 26 ms |
| Gọi mô hình (câu đi lớp mô hình) | 8 | 5,1 s | 39,1 s |
| Kiểm chứng K1–K3 | 8 | 3,5 ms | — |
| Hỏi lại cùng câu (bộ đệm trúng 8/8) | 8 | 29 ms | 43 ms |
| Nạp mô hình khi lạnh | 1 | 3,8 s | — |
| HTTP toàn trình, bộ cuối, lớp quy tắc | 23 | 99 ms | — |
| HTTP toàn trình, bộ cuối, lớp mô hình | 20 | 5,0 s | — |

\* Một câu tiếng Anh ở lớp quy tắc gọi mô hình để dịch phần còn tiếng Việt, mất 16,4 s.

- **RAM:** mỗi mô hình 3B Q4_K_M khoảng 2,2–2,4 GB, nhúng 0,39 GB.
- **Điểm bất thường:** một yêu cầu mất 534 s (F36) và một yêu cầu khoảng 40 phút ở lần chạy trước. Cả hai là lỗi chờ Ollama. Bản `7022e5d` đã thêm giới hạn 90 giây × 1 lần thử lại; lần F36 xảy ra trên đúng bản này, nên vẫn cần theo dõi khi triển khai.
- **Q8_0:** không đo lại vì không còn artifact.

## 6. Tổng kết điều kiện chốt

| Nhóm | Trạng thái |
|---|---|
| P0 phân quyền | **Đạt.** 18/18 gốc, 6/6 bổ sung (ghi trái phạm vi, giảng viên đúng phân công, điều phối hợp lệ, tham số phạm vi giả, chữ ký giả/hết hạn/phát lại/sửa nội dung, thu hồi quyền). Chưa kiểm thử đủ 109 mã quyền. |
| P0 QR | **Đạt.** 11/11 gốc, 3/3 bổ sung (tải lại, mở lại lượt, quét đồng thời); chỉ lưu SHA-256, cột `token_plain` đã xóa. |
| P1 kho tri thức | **Đạt** trong 8 phép thử đã xác định và 45 truy vấn kiểm tra collection. |
| P1 UniBot tuyển sinh | **Đạt** trong bộ đã kiểm thử: không còn học phí thiếu căn cứ hay dữ liệu riêng tư; luồng tư vấn 15/15. |
| P1 UniBot học viên | **Có cải thiện, còn lỗi**: bộ cuối 41/50 (lỗi chủ yếu ở lớp mô hình và nhóm so sánh), xem mục 4 và `00_changes.md` mục 5. |
| P2 | Có bộ cuối độc lập, đo hiệu năng tách lớp, smoke test có khởi động lại. Không có script Playwright 912 lượt và quy trình duyệt 16 bước gốc; thay bằng smoke test và 8 phép thử kho tri thức mới, **không phải cùng phép thử cũ**. |

## 7. Nội dung cần cập nhật trong khóa luận

- **Chương 3 (thiết kế):**
  - Kiến trúc xác thực nội bộ HMAC giữa frontend và backend; backend không mở ra ngoài.
  - Kiểm tra lại khóa tài khoản và quyền ở mỗi yêu cầu.
  - Phân quyền điểm danh theo phạm vi chương trình và phân công giảng viên (bảng `faculty_accounts`).
  - Bảng `attendance_qr_tokens` chỉ còn `token_hash`; thu hồi mã khi đóng/mở lượt; chỉ mục UNIQUE chống ghi trùng.
  - Định nghĩa lại K1–K3 theo `bot_verify.py`, kèm kiểm tra đối tượng – thuộc tính – giá trị.
  - Tách collection vector theo đối tượng; BM25 là phương án truy xuất chính.
- **Chương 4 (kết quả):**
  - Thay số liệu RBAC (13/18 → 24/24) và QR (10/11 → 14/14).
  - TN01 báo theo bảng TP/FN/FP/TN cũ và mới, ghi rõ bộ phát triển.
  - TN03 kết luận BM25 tốt hơn RRF trên kho này.
  - Kết quả độc lập lấy từ bộ cuối 41/50, không lấy bộ 50 cũ (46/50, bộ phát triển).
  - UniBot tuyển sinh báo cả chấm cũ và chấm mới.
- **Chương 5 (hạn chế, hướng phát triển):**
  - QR không chứng minh hiện diện vật lý.
  - Kiểm chứng chưa bao phủ ngữ nghĩa không có số và câu so sánh.
  - Ollama có thể treo, cần giới hạn thời gian chờ.
  - Chưa rà toàn bộ ~400 route theo IDOR tham số.
  - Bộ cuối chưa do người khác giữ riêng.
