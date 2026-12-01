# Thay đổi mã nguồn đợt hoàn thiện trước bảo vệ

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

## 1. P0 — Xác thực và phân quyền backend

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

## 2. P0 — QR động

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

## 3. P1 — UniBot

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

## 4. Cách chạy

Xem `README.md`, `DOCKER.md`, `10_environment.md`. Cần đặt cùng giá trị `INTERNAL_API_SECRET` ở `backend/.env` và `frontend/.env` (Docker: `.env` cạnh `docker-compose.yml`). Kiểm thử: `scripts/run_final.sh`, `scripts/smoke_test.py`.

## 5. Lỗi còn lại đã biết (chưa sửa để giữ phiên bản đã kiểm thử)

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


## 6. Sửa sau đợt chạy chốt (phát hiện khi người dùng kiểm tra thủ công)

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
