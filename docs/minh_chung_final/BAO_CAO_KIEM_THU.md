# Báo cáo kiểm thử SmartUni sau hoàn thiện

Gộp từ 11_summary.md, 00_changes.md và 10_environment.md trong gói minh chứng.

## Tổng hợp kết quả trước/sau

- Trước: commit `a9d64ec` (gói `minh_chung_ch4`).
- Sau: commit `7022e5d`.
- Đợt chạy chốt: một lần duy nhất trên bản sao CSDL mới, máy cắm sạc (`run_final.log`).
- Các thư mục **không phải kết quả chốt**:
  - `run1_commit_c3958d7/`: lần chạy trên commit trước bản sửa ổn định.
  - `discarded_overlap_run/`: hai lần chạy bị chồng lên nhau, loại bỏ.

### 1. Bảng trước/sau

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

### 2. Kiểm chứng K1–K3 (TN01, cùng tập đầu ra, cùng nhãn)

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

### 3. Định tuyến (TN02, 40 câu)

| | Bật độ phủ từ | Tắt độ phủ từ |
|---|---:|---:|
| Định tuyến đúng | 36/40 | 17/40 |
| Lớp quy tắc trả lời sai ý định | 3 | 23 |

21 câu đổi lớp xử lý khi bật/tắt. Kết quả không đổi so với trước vì cơ chế độ phủ từ được giữ nguyên. Các sửa đổi định tuyến nhắm vào nhóm câu so sánh, chuyên cần cao/thấp nhất, hồ sơ đầu vào kèm GPA và mức giảm học phí.

### 4. Bộ cuối 50 câu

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

### 5. Hiệu năng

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

### 6. Tổng kết điều kiện chốt

| Nhóm | Trạng thái |
|---|---|
| P0 phân quyền | **Đạt.** 18/18 gốc, 6/6 bổ sung (ghi trái phạm vi, giảng viên đúng phân công, điều phối hợp lệ, tham số phạm vi giả, chữ ký giả/hết hạn/phát lại/sửa nội dung, thu hồi quyền). Chưa kiểm thử đủ 109 mã quyền. |
| P0 QR | **Đạt.** 11/11 gốc, 3/3 bổ sung (tải lại, mở lại lượt, quét đồng thời); chỉ lưu SHA-256, cột `token_plain` đã xóa. |
| P1 kho tri thức | **Đạt** trong 8 phép thử đã xác định và 45 truy vấn kiểm tra collection. |
| P1 UniBot tuyển sinh | **Đạt** trong bộ đã kiểm thử: không còn học phí thiếu căn cứ hay dữ liệu riêng tư; luồng tư vấn 15/15. |
| P1 UniBot học viên | **Có cải thiện, còn lỗi**: bộ cuối 41/50 (lỗi chủ yếu ở lớp mô hình và nhóm so sánh), xem mục 4 và `00_changes.md` mục 5. |
| P2 | Có bộ cuối độc lập, đo hiệu năng tách lớp, smoke test có khởi động lại. Không có script Playwright 912 lượt và quy trình duyệt 16 bước gốc; thay bằng smoke test và 8 phép thử kho tri thức mới, **không phải cùng phép thử cũ**. |

### 7. Nội dung cần cập nhật trong khóa luận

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

## Thay đổi mã nguồn đợt hoàn thiện trước bảo vệ

- Commit gốc (đợt kiểm thử trước): `a9d64ec`
- Nhánh: `hoan-thien-bao-ve`
- Commit được kiểm thử chốt: `7022e5d`

| Commit | Nội dung |
|---|---|
| `c9e4e06` | P0: xác thực nội bộ, phân quyền điểm danh, QR chỉ lưu băm |
| `2c8ac67` | Đóng băng bộ kiểm thử cuối 50 câu trước khi sửa UniBot; script kiểm thử |
| `630ef1c` | P1: bộ kiểm chứng K1–K3 mới, UniBot tuyển sinh, tách collection, BM25 mặc định |
| `c3958d7` | P1: định tuyến học viên theo nhóm nghiệp vụ, từ chối câu hỏi về học viên khác |
| `7022e5d` | Ổn định: giới hạn thời gian chờ mô hình; báo không có thông tin thì chuyển cán bộ; hướng dẫn triển khai |

### 1. P0 — Xác thực và phân quyền backend

**Nguyên nhân gốc:**
- Backend tin header `X-User-Id`, `X-Program-Scopes` do bên gọi tự đặt.
- Backend lắng nghe `0.0.0.0:8026` và không xác thực.
- Trạng thái khóa tài khoản chỉ được kiểm tra lúc đăng nhập.
- API điểm danh chỉ kiểm tra quyền ở frontend.
- Tài khoản giảng viên không liên kết với hồ sơ `faculty`.

**Thay đổi:**

| Tệp | Thay đổi |
|---|---|
| `backend/internal_auth.py`, `frontend/internal_auth.py` (mới) | Chữ ký HMAC-SHA256 trên phương thức, đường dẫn + query, SHA-256 nội dung, thời điểm (lệch tối đa 60 giây), nonce chống phát lại và các header danh tính/phạm vi. Frontend cài bộ ký vào `requests.Session.send` cho mọi yêu cầu tới `API_BASE_URL`. |
| `backend/main.py` | `before_request` từ chối mọi yêu cầu thiếu hoặc sai chữ ký (401); kiểm tra người dùng còn tồn tại và chưa bị khóa ở mỗi yêu cầu. `_resolve_ops_actor` chỉ lấy danh tính đã xác minh, bỏ tham số `user_id`. Phạm vi chương trình lấy từ CSDL (`_trusted_scopes`); header/tham số chỉ được thu hẹp, không mở rộng. Thêm `/auth/session-check`. Học viên không được gọi API danh sách học viên. Sáu route điểm danh dùng chung `_attendance_guard`. Mặc định lắng nghe `BACKEND_HOST=127.0.0.1`. |
| `frontend/main.py` | Mỗi yêu cầu của người đã đăng nhập gọi `/auth/session-check`; nhận 401 thì xóa phiên và chuyển về trang đăng nhập. Nhờ đó phiên cũ của tài khoản bị khóa hoặc bị thu hồi quyền không dùng được nữa. |
| `backend/access_control.py` (mới) | Kiểm tra quyền chức năng, phạm vi chương trình của lớp (ngoài phạm vi trả 404 để che sự tồn tại) và phân công giảng viên (`faculty_accounts` × `teaching_assignments`) cho xem, mở/đóng lượt, phát mã, sửa điểm danh. Giảng viên không xác định được phân công thì bị từ chối. |
| `docker-compose.yml` | Backend dùng `expose` thay vì `ports` (không publish ra host); bắt buộc `INTERNAL_API_SECRET` cho cả hai service. |

### 2. P0 — QR động

| Tệp | Thay đổi |
|---|---|
| `backend/lesson_attendance.py` | Bỏ ghi `token_plain`. Mở hoặc đóng lượt thì thu hồi mọi mã còn hạn của lượt đó, nên mã của lần mở trước không có hiệu lực lại. Kiểm tra lượt còn mở trước khi kiểm tra hạn (thông báo đúng "lượt đã đóng"). `BEGIN IMMEDIATE` tuần tự hóa lượt quét; `IntegrityError` được xử lý thành "đã điểm danh". Giữ nguyên chu kỳ 20 giây, hạn 25 giây, hai lượt dùng chung giao diện, thuật toán và API. |
| `backend/access_control.py` | Migration: xóa giá trị và `DROP COLUMN token_plain`; tạo chỉ mục `UNIQUE(attendance_session_id, student_id)` khi không có bản ghi trùng; tạo bảng `faculty_accounts` và liên kết giảng viên theo họ tên đã chuẩn hóa. |

**Migration và khôi phục:**
- Migration chạy tự động trong `init_db`, lặp lại an toàn (lần hai không thay đổi gì).
- Sao lưu trước khi sửa: `backend/db/backups/website_before_hoanthien_20261201_0547.db`.
- Khôi phục: dừng backend, chép bản sao lưu đè `backend/db/website.db`, chạy commit `a9d64ec`.
- Bảng `faculty_accounts` và chỉ mục mới có thể xóa mà không ảnh hưởng dữ liệu nghiệp vụ.
- Cột `token_plain` đã xóa không cần khôi phục, vì token chỉ có hiệu lực 25 giây.

### 3. P1 — UniBot

| Tệp | Thay đổi |
|---|---|
| `backend/bot_verify.py` (mới) | Bộ kiểm chứng dùng chung. **K1**: phân biệt báo thiếu thông tin với đầu ra hỏng (quá ngắn, chữ nước ngoài). **K2**: trích số theo kiểu (ngày đủ dd/mm/yyyy, giờ, tiền có đơn vị "triệu"/VND/USD, phần trăm, số thập phân Việt/Anh, phân số "3/3 môn"); số chỉ có trong câu hỏi không được tính là căn cứ. K2 còn đối chiếu đối tượng – thuộc tính – giá trị với dữ liệu có cấu trúc: điểm thi/quá trình/tổng kết và chuyên cần theo môn, còn/đã đóng/phải đóng/gốc/giảm theo khoản phí, ngày thuộc sự kiện của môn, trạng thái môn (miễn, chưa đạt, đang học, chưa công bố), các phủ định ("không trượt môn nào", "không có khoản quá hạn"…), "tiếp theo / cao nhất / thấp nhất", điểm thi viết, GPA. **K3**: mã học phần thuộc dữ liệu của tài khoản. |
| `backend/student_bot.py` | `sheet_answer` dùng `verify_answer`. Bị loại vì căn cứ thì trả lời lại bằng lớp quy tắc khi có ý định cá nhân, nếu không thì chuyển cán bộ; mô hình báo thiếu thông tin thì chuyển cán bộ. Nhận diện câu hỏi về học viên khác (tên, mã học viên, "cả lớp", "học viên khác") và từ chối rõ ràng. Định tuyến theo nhóm nghiệp vụ: so sánh các môn được nêu, chuyên cần cao/thấp nhất, hồ sơ đầu vào kèm GPA, câu hỏi về mức giảm/phần trăm học phí. |
| `backend/admission_bot.py` | Từ chối yêu cầu dữ liệu cá nhân (liên hệ của người khác; điểm/hồ sơ của người cụ thể hoặc nhóm người) trước khi gọi mô hình. Câu trả lời của mô hình phải qua K2 với ngữ cảnh đã truy xuất (bỏ ký hiệu nguồn `[1]`, `[Tài liệu 1, 2]`), sai thì chuyển cán bộ. Tách collection `admission_kb` / `student_kb`, có metadata audience/kind/ref_id/program. `BOT_RETRIEVAL=bm25` mặc định (`hybrid` tùy chọn). Kho học viên lọc cứng theo chương trình. |
| `backend/rag_service.py` | `BOT_LLM_TIMEOUT` (mặc định 90 giây) và `BOT_LLM_RETRIES` (mặc định 1), thay cho 300 giây × 3 lần (đã gây một yêu cầu treo khoảng 40 phút trong đợt chạy thử). |

**Quyết định thiết kế:**
- **Chọn BM25** vì trên 45 câu (bộ phát triển) luồng thật BM25 đạt Recall@3 0,782 / MRR@3 0,919, cao hơn hybrid (0,644 / 0,826).
- **Không huấn luyện lại LoRA**, vì lỗi nằm ở định tuyến, kiểm chứng và dữ liệu tổng hợp.
- **Không thay mô hình nhúng.**

### 4. Cách chạy

Xem `README.md`, `DOCKER.md`, `10_environment.md`. Cần đặt cùng giá trị `INTERNAL_API_SECRET` ở `backend/.env` và `frontend/.env` (Docker: `.env` cạnh `docker-compose.yml`). Kiểm thử: `scripts/run_final.sh`, `scripts/smoke_test.py`.

### 5. Lỗi còn lại đã biết (chưa sửa để giữ phiên bản đã kiểm thử)

1. K2 chọn sai nhánh khi câu vừa có "bài học tiếp theo" vừa có "Final" (U21 bộ phát triển). **Hướng sửa:** kiểm tra cụm "buổi/bài học tiếp theo" trước nhánh lịch thi.
2. K2 chưa có mẫu cho:
   - "chưa có lịch cụ thể", "không có điểm tổng kết", "with no final score", "no course with exemption";
   - điểm phỏng vấn đầu vào.

   (Từ bộ cuối: F18, F23, F24, F30, F31.)
3. Nhận diện tên học viên khác bỏ sót khi tên đứng ngay trước dấu câu (F45, không lộ dữ liệu).
4. Câu hỏi ngoài dữ liệu nhưng có từ khóa môn học (F35, "giảng viên môn X") bị lớp quy tắc trả lời lệch ý.
5. Mô hình đôi khi báo "không có thông tin" dù hồ sơ có mức giảm học phí (F50, U48): an toàn nhưng chuyển cán bộ không cần thiết.
6. Không thể xác minh toàn bộ ngữ nghĩa: lỗi diễn đạt, đại từ ("môn này"), khẳng định quy trình không có số (U36) vẫn có thể lọt.
7. Kiểm kê route: lớp chữ ký chặn mọi route khi gọi thẳng, nhưng chưa rà từng route trong số ~400 route backend để tìm lỗi IDOR theo tham số (ví dụ email học viên). Đã rà và kiểm thử các route trong phạm vi 24 phép thử RBAC.

## Cấu hình và điều kiện thực nghiệm (đợt hoàn thiện)

Ngày chạy: 01/12/2026. Commit mã nguồn được kiểm thử: xem `00_changes.md`.

### Phần cứng và hệ điều hành

| Mục | Giá trị |
|---|---|
| CPU | Intel Core i7-1165G7 (thế hệ 11), 2,80 GHz, 4 nhân 8 luồng |
| RAM | 19,7 GB |
| GPU | Intel Iris Xe (tích hợp); mô hình chạy 100% CPU |
| Hệ điều hành | Windows 11 Home Single Language 10.0.26300 |
| Nguồn điện | **Cắm sạc** trong toàn bộ đợt chạy chốt (Win32_Battery BatteryStatus = 2, pin 100% lúc bắt đầu) |
| Chế độ điện | Power scheme "best" |

### Phần mềm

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

### Mô hình

| Vai trò | Tên | Digest | Lượng tử hóa | Dung lượng |
|---|---|---|---|---|
| UniBot học viên (`STUDENT_CHAT_MODEL`) | `unibot-hv2-q4` (Qwen2.5-3B + LoRA vòng 2) | `d6d4352ff62f` | Q4_K_M | 1,93 GB |
| UniBot tuyển sinh (`CHAT_MODEL`) | `qwen2.5:3b` | `357c53fb659c` | Q4_K_M | 1,93 GB |
| Nhúng vector | `nomic-embed-text` | `0a109f422b47` | F16 | 0,27 GB |

Tham số: temperature 0, max_tokens 350 (học viên) / 600 (tuyển sinh), không gửi lịch sử cho bot học viên, `BOT_LLM_HITS=3`, `BOT_RETRIEVAL=bm25` (mặc định sau TN03). Mô hình q8_0 không còn trên máy nên không đo lại.

### Môi trường kiểm thử

| Mục | Giá trị |
|---|---|
| Cơ sở dữ liệu | Bản sao mới của `backend/db/website.db` tạo 09:44 ngày 01/12/2026 (`website_final.db`); dữ liệu gốc đã sao lưu ở `backend/db/backups/website_before_hoanthien_20261201_0547.db` |
| Chroma | Thư mục riêng của môi trường thử (`CHROMA_DIR`), không dùng chỉ mục của server chính |
| Máy chủ | Backend 127.0.0.1:8036, frontend 127.0.0.1:8037, cùng mã nguồn với cổng 8026/8027 |
| Khóa nội bộ | `INTERNAL_API_SECRET` lấy từ `backend/.env` và `frontend/.env` (không đưa vào minh chứng, không commit) |
| Dữ liệu mẫu | `E2eMba`, `E2eMms`, `E2eMscm` (giả định); bổ sung trong bản sao: `QrTestHv2`, `RbacLocked`, `RbacRevoke` |

### Cách chạy lại

```
set EVIDENCE_DB=<bản sao website.db>
set CHROMA_DIR=<thư mục chroma riêng>
REM backend: DB_PATH=%EVIDENCE_DB% PORT=8036; frontend: API_BASE_URL=http://127.0.0.1:8036 PORT=8037
bash backend/evidence/run_final.sh
python backend/evidence/smoke_test.py before   (khởi động lại backend + frontend)   python backend/evidence/smoke_test.py after
```

Các phép đo thời gian dùng `time.perf_counter()` tại máy khách (HTTP toàn trình) hoặc trong tiến trình (`route()`), ghi rõ trong từng tệp.


### 6. Sửa sau đợt chạy chốt (phát hiện khi người dùng kiểm tra thủ công)

- **Lỗi:** với E2eMscm, "tôi còn phải học bao nhiêu môn nữa" trả lời "không có môn nào chưa học". Bot chỉ đếm môn chưa bắt đầu, bỏ qua môn chưa đạt và môn đang học. "Kỳ này" chỉ báo 1 môn vì chuyên đề tốt nghiệp (CDTN) không gắn học kỳ, và phiếu dữ liệu gửi mô hình cũng ghi "có 1 môn".
- **Sửa** (`backend/student_bot.py`):
  - Câu "còn phải học / còn lại / chưa học xong / còn mấy môn" đếm mọi môn chưa hoàn thành, kèm trạng thái.
  - "Chưa học" chỉ còn nghĩa chưa bắt đầu.
  - "Kỳ này" gộp các học phần đang thực hiện không gắn học kỳ, cả ở lớp quy tắc lẫn phiếu dữ liệu.
- **Kiểm tra:**
  - E2eMscm: còn 3 môn (MSCM102 chưa đạt, MSCM103 đang học, CDTN đang học); kỳ này 2 môn/học phần.
  - E2eMms: còn 1. E2eMba: không còn môn nào.
  - Hồi quy 140/140.
- **Lưu ý:** bộ cuối 50 câu đã chạy trên `7022e5d`, trước bản sửa này, nên chưa phản ánh bản sửa. Bộ cuối không có câu nào hỏi số môn còn lại.
