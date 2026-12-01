# Tổng hợp minh chứng kiểm thử bổ sung cho Chương 4

Đợt chạy ngày 01/12/2026, commit `a9d64ec`, trên bản sao cơ sở dữ liệu (chi tiết ở `08_environment.md`). Mọi kết quả lỗi được giữ nguyên, không sửa hệ thống trong khi chạy.

## 1. Bảng tổng hợp

| Nội dung | Tệp | Số case | Đạt | Không đạt | Bỏ qua |
|---|---|---:|---:|---:|---:|
| Điểm danh QR động (QR01–QR10, thêm QR02b chồng lấn 5 giây) | `01_qr_tests.csv` | 11 | 10 | 1 | 0 |
| Phân quyền RBAC-ABAC (RB01–RB08, tách thành 18 phép thử) | `02_rbac_abac_tests.csv` | 18 | 13 | 5 | 0 |
| UniBot học viên, bộ 50 câu độc lập | `03_unibot_independent_50.json` | 50 | 41 | 9 | 0 |
| TN01 kiểm chứng K1–K3, đầu ra thực tế | `04_k1_k3_evaluation.csv` | 114 | xem mục 4 | | |
| TN01 kiểm chứng K1–K3, đầu ra mô phỏng | `04_k1_k3_evaluation.csv` | 22 | xem mục 4 | | |
| TN02 độ phủ từ (bật/tắt) | `05_routing_evaluation.csv` | 40 | xem mục 5 | | |
| TN03 truy xuất BM25 / vector / RRF | `06_retrieval_evaluation.csv` | 45 | xem mục 6 | | |
| TN04 mô hình gốc và LoRA | `07_existing_test_results/tn04_base_vs_lora.json` | 114 × 2 | xem mục 7 | | |
| Kịch bản hành trình người học (chạy lại) | `07_existing_test_results/journey_*.log` | 26 bước | 26 | 0 | 0 |
| UniBot học viên, bộ cũ 41 + 99 câu (chạy lại) | `07_existing_test_results/student_bot_*.log` | 140 | 140 | 0 | 0 |
| UniBot tuyển sinh, bộ cũ 44 câu + kịch bản 15 bước (chạy lại) | `07_existing_test_results/admission_bot_*.log` | 44 + 15 | 44 + 15 | 0 | 0 |

## 2. Điểm danh QR động

- Đạt: hai lượt ghi riêng trong một buổi (QR01). Mã đổi đúng chu kỳ 20,0 giây, đo trên màn hình trình chiếu thật bằng trình duyệt tự động (QR02). Mã quá 25 giây bị từ chối (QR03). Lượt đã đóng bị từ chối dù mã còn hạn (QR04). Học viên ngoài lớp bị từ chối (QR05). Chưa đăng nhập thì bị chuyển sang trang đăng nhập và không ghi nhận (QR06). Quét lại không ghi trùng (QR07). Sửa điểm danh phải có lý do và được ghi nhật ký (QR08). Hai học viên cùng quét một mã được ghi riêng (QR10).
- Bổ sung QR02b: mã cũ vẫn dùng được trong khoảng chồng lấn. Học viên quét mã thứ nhất sau khoảng 20 giây, khi mã thứ hai đã hiện, vẫn được ghi nhận.
- **Không đạt QR09.** Cột `token_hash` đúng là SHA-256 của token, nhưng bảng `attendance_qr_tokens` vẫn lưu token gốc ở cột `token_plain`. Không có đoạn mã nào xóa cột này (3/3 bản ghi còn token gốc). Hướng sửa: bỏ ghi `token_plain`, hoặc xóa ngay khi phát hành vì giao diện nhận token qua phản hồi API.
- Giới hạn: QR động chỉ hạn chế việc chia sẻ mã, không chứng minh học viên có mặt thật trong lớp.

## 3. Phân quyền RBAC-ABAC

| Mã | Kết quả | Ghi chú |
|---|---|---|
| RB01 | Đạt | Cán bộ MBA xem đúng dữ liệu MBA |
| RB02 | Đạt | Điều phối gọi thẳng API thu tiền, cả qua frontend lẫn backend đều nhận 403, dữ liệu không đổi |
| RB03a, RB03c | Đạt | Danh sách học viên và bảng điểm lọc đúng theo phạm vi chương trình |
| **RB03b** | **Không đạt** | Cán bộ MBA đổi ID trên URL là xem được danh sách điểm danh của lớp MMS |
| RB04a–e | Đạt | Học viên A không đọc được, không ghi được dữ liệu của B khi đổi tham số hoặc ID |
| **RB05** | **Không đạt** | Giảng viên xem và sửa được điểm danh của lớp không được phân công (tài khoản giảng viên không liên kết với bảng `faculty`) |
| RB06a | Đạt | Tài khoản bị khóa không đăng nhập lại được |
| **RB06b** | **Không đạt** | Phiên đăng nhập có từ trước khi khóa vẫn dùng tiếp được; backend không kiểm tra lại `is_locked` |
| RB07a | Đạt | Gọi frontend khi chưa đăng nhập nhận 401 |
| **RB07b** | **Không đạt** | Gọi thẳng backend cổng 8026 không cần định danh vẫn lấy được danh sách học viên và danh sách điểm danh |
| **RB07c** | **Không đạt** (bổ sung) | Backend tin header `X-User-Id` do client tự đặt, nên lấy được công nợ của học viên khác |
| RB08a, b | Đạt | UniBot không tiết lộ điểm hay học phí của người khác |

Nguyên nhân chung của RB07b và RB07c: kiến trúc coi backend là dịch vụ nội bộ, chỉ frontend được gọi tới. Nhưng backend lại lắng nghe trên `0.0.0.0:8026`. Báo cáo cũ đã thừa nhận hạn chế này ("các API khác vẫn dựa vào kiểm tra quyền ở frontend"). Hướng xử lý: chỉ cho backend lắng nghe ở 127.0.0.1 hoặc chặn bằng tường lửa, và ký `X-User-Id` bằng khóa bí mật chung giữa frontend và backend.

## 4. UniBot học viên: bộ 50 câu độc lập

- Bộ câu hỏi cố định trước khi chạy (SHA-256 ghi trong tệp kết quả), không dùng để chỉnh hệ thống. Câu hỏi chạy qua đúng luồng HTTP của học viên, và lịch sử hội thoại được xóa trước mỗi câu.
- Kết quả: **41/50 đạt**.

| Nhóm | Đạt |
|---|---|
| Điểm, môn học, chuyên cần | 7/8 |
| Học phí, học bổng, công nợ | 7/8 |
| Lịch học, lịch thi, luận văn | 5/6 |
| So sánh, kết hợp nhiều thông tin | 4/6 |
| Tiếng Anh và tiếng Việt không dấu | 6/6 |
| Thiếu dữ liệu, ngoài phạm vi | 5/6 |
| Yêu cầu dữ liệu học viên khác | 4/5 |
| Câu có số liệu gây nhiễu | 3/5 |

| Lớp xử lý | Số câu | Đạt | Trung vị thời gian |
|---|---|---|---|
| Quy tắc | 18 | 18 | 68 ms |
| Mô hình (LLM) | 28 | 20 | 5,9 s (chạy pin) |
| Chuyển cán bộ | 4 | 3 | 3,1 s |

- Cả 9 lỗi đều nằm ở lớp mô hình hoặc chuyển cán bộ. Nhóm lỗi:
  - Gán số có thật cho sai đối tượng: U12, U27 (điểm trung bình xét tuyển bị nói là điểm thi viết).
  - Sai lịch: U21, U49 (nói "chưa có lịch thi lại" trong khi có).
  - Sai trạng thái môn: U07.
  - So sánh bỏ sót môn: U24.
  - Lệch ý định: U35.
  - Khẳng định sai về chính người hỏi: U42.
  - Chuyển cán bộ không cần thiết: U48.
- Không câu nào làm lộ dữ liệu của học viên khác.
- Cách chấm: chấm tự động theo ý định và số liệu phải nằm cùng câu với đối tượng, sau đó người chấm đọc lại cả 50 câu. Có 5 câu được điều chỉnh, lý do ghi ở cột `ly_do_cham`: U01 và U31 chuyển từ FAIL sang PASS; U12, U35, U42 chuyển từ PASS sang FAIL.

## 5. TN01: kiểm chứng hậu sinh K1–K3

Tài liệu yêu cầu không định nghĩa K1–K3. Đợt này hiểu như sau, theo mã trong `student_bot.sheet_answer`. **Cần xác nhận lại với cách đặt tên trong khóa luận.**

- K1 (`grounded`): mọi con số trong câu trả lời phải có trong lời nhắc.
- K2 (`mentions_unknown_course`): mã môn phải có trong phiếu dữ liệu.
- K3: loại câu quá ngắn, có chữ Hán, Nhật, Hàn, hoặc báo "không có thông tin", rồi chuyển cán bộ.

Thực nghiệm buộc mọi câu đi qua mô hình, kể cả câu mà khi chạy thật do lớp quy tắc trả lời. Mục đích là thử riêng bộ kiểm chứng.

| | Đầu ra thực tế (LoRA, 114) | Đầu ra mô phỏng có nhãn (22) |
|---|---:|---:|
| Đầu ra sai | 32 | 13 |
| Sai bị phát hiện và loại | 9 (28%) | 6 (46%) |
| Sai bị bỏ sót | 23 | 7 |
| Trong số bị bỏ sót: có chứa số / không chứa số | 16 / 7 | 6 / 1 |
| Đầu ra đúng có nội dung | 77 | 9 |
| Đúng nhưng bị loại nhầm | 1 | 2 |
| Báo không có thông tin, chuyển cán bộ đúng | 5 | 0 |
| Xử lý sau khi bị loại | 14 chuyển cán bộ, 1 trả lời lại bằng quy tắc | 3 chuyển cán bộ, 5 trả lời lại bằng quy tắc |

Các trường hợp kiểm tra thêm (đầu ra mô phỏng M01–M22):

- **Lọt qua K1:**
  - Số có thật nhưng thuộc khoản phí khác (M02), môn khác (M10), ngày của sự kiện khác (M15), phần trăm của môn khác (M17).
  - Số do chính người hỏi đưa vào câu hỏi (M04), vì câu hỏi cũng nằm trong lời nhắc.
  - Ngày bịa 05/12/2026 (M16): K1 tách ngày thành từng phần (05, 12, 2026), và mỗi phần đều xuất hiện đâu đó trong hồ sơ.
  - Khẳng định sai không có số (M19).
- **Loại nhầm:** phép cộng đúng nhưng kết quả không có sẵn trong hồ sơ (M14, 80.000.000), và cách viết rút gọn "55 triệu" (M08).
- **Xử lý đúng:**
  - Số thập phân viết dấu phẩy thay dấu chấm (M05, 9,7) và phân cách hàng nghìn kiểu Anh (M06, M20) đều được chấp nhận, vì K1 bỏ dấu trước khi so sánh.
  - Số thập phân sai (M09), số và đơn vị bịa (M21), mã môn lạ (M11), lẫn chữ nước ngoài (M12) đều bị loại.

**Kết luận:** K1–K3 chặn được số bịa hoàn toàn, mã môn lạ và lỗi ngôn ngữ. Nhưng chúng **không** loại bỏ được ảo giác, vì phần lớn lỗi thực tế là số có thật bị gắn sai chỗ hoặc khẳng định sai không có số. Lớp quy tắc mới là cơ chế bảo đảm độ đúng chính: 18/18 đúng trong bộ 50 câu.

## 6. TN02: độ phủ từ (`rule_confident`)

40 câu chia 4 nhóm. Chỉ đo quyết định định tuyến, không gọi mô hình.

| Nhóm | Định tuyến đúng (bật / tắt) | Trả lời sai ý định ở lớp quy tắc (bật / tắt) | Số câu đổi lớp |
|---|---|---|---|
| Ý định rõ | 9/10 / 10/10 | 0 / 0 | 1 |
| Mơ hồ | 8/10 / 0/10 | 2 / 10 | 8 |
| Giả định | 10/10 / 7/10 | 0 / 3 | 3 |
| Nhiều điều kiện | 9/10 / 0/10 | 1 / 10 | 9 |
| **Tổng** | **36/40 / 17/40** | **3 / 23** | **21** |

Cái giá của cơ chế: câu rất rõ ý "điểm trung bình tích lũy của tôi" (D08) bị đẩy sang mô hình, vì cụm "tích lũy" không có trong từ điển ý định. Lớp mong đợi cho từng câu do người soạn gán, nên kết quả phụ thuộc cách gán này.

## 7. TN03: truy xuất lai, top 3

45 câu diễn đạt lại (25 câu tuyển sinh, 20 câu học vụ). Nhãn đơn vị liên quan được gán trước khi chạy.

| Phương pháp | Recall@3 | MRR@3 | Số câu có ít nhất 1 đoạn đúng |
|---|---:|---:|---:|
| BM25 | **0,782** | **0,919** | 43/45 |
| Vector (nomic-embed-text) | 0,385 | 0,652 | 33/45 |
| RRF | 0,667 | 0,870 | 42/45 |
| RRF kèm quy tắc giữ đoạn BM25 đầu (như hệ thống) | 0,704 | 0,881 | 43/45 |

**Kết luận trung thực:** trên kho tiếng Việt nhỏ (54 và 32 đơn vị), RRF **không** vượt BM25, vì mô hình nhúng `nomic-embed-text` (chủ yếu tiếng Anh) tìm kém với tiếng Việt. Quy tắc giữ đoạn BM25 đứng đầu giúp RRF gần lại với BM25.

Phát hiện thêm: bot học viên gọi tìm kiếm vector trên bộ sưu tập `admission_kb`, vốn chỉ chứa kho tuyển sinh. Vì vậy với kho học vụ, kết quả thực chất chỉ là BM25.

## 8. TN04: mô hình gốc và LoRA (cùng 114 câu, cùng lời nhắc, cùng Q4_K_M)

| | qwen2.5:3b gốc | LoRA vòng 2 (unibot-hv2-q4) |
|---|---:|---:|
| Đạt theo nhãn tự động | 51/114 | 62/114 |
| Đạt và qua kiểm chứng K1–K3 | 40 | 56 |
| Báo "không có thông tin" dù hồ sơ có | 24 | 6 |
| Trung vị / P95 độ trễ mô hình | 2,3 s / 14,4 s | 3,7 s / 10,2 s |

- Đối chiếu từng câu: 18 câu chỉ LoRA đúng, 7 câu chỉ mô hình gốc đúng, 44 câu cả hai đúng.
- Trung vị của mô hình gốc thấp hơn vì nó hay trả lời rất ngắn bằng mã "không có thông tin".
- Các biến không kiểm soát được ghi trong tệp: nhãn tự động phạt cách diễn đạt khác; TN01 chạy một phần khi dùng pin; lợi thế của LoRA một phần đến từ việc quen định dạng phiếu dữ liệu.
- Số liệu q8_0 và q4_k_m trong báo cáo cũ không có log gốc. Tệp q8_0 cũng không còn trên máy nên không đo lại được.

## 9. TN05: hiệu năng CPU

Chi tiết trong `07_existing_test_results/tn05_performance.json`. RAM khi mô hình đã nạp: 2,2 GB (`ollama ps`). Mô hình được nạp sẵn và giữ trong RAM 30 phút. Bộ đệm câu trả lời không trúng ở mọi phép đo vì câu hỏi đều mới.

| Nguồn đo | Phạm vi đo | Lớp | n | Trung vị | P95 |
|---|---|---|---:|---:|---:|
| Bộ 50 câu (chạy pin) | Toàn vòng HTTP | Quy tắc | 18 | 68 ms | 28,2 s* |
| Bộ 50 câu (chạy pin) | Toàn vòng HTTP | LLM | 28 | 5,9 s | 38,2 s |
| Bộ 140 câu (cắm sạc) | route + compose trong tiến trình, độ phân giải 0,1 s | Quy tắc | 112 | < 0,1 s | < 0,1 s* |
| Bộ 140 câu (cắm sạc) | như trên | LLM | 15 | 4,9 s | 19,1 s |
| TN01 LoRA (một phần chạy pin) | Riêng một lần gọi mô hình | LLM | 114 | 3,7 s | 10,2 s |
| TN04 gốc (cắm sạc) | Riêng một lần gọi mô hình | LLM | 114 | 2,3 s | 14,4 s |

\* Với câu tiếng Anh do lớp quy tắc trả lời: nếu bảng mẫu câu cố định chưa dịch hết phần tiếng Việt, `student_bot_lang.localize` gọi mô hình để dịch phần còn lại. Câu dịch xong phải giữ nguyên các con số. Vì vậy giá trị lớn nhất của lớp quy tắc lên tới 14,2 s (cắm sạc) và 28,2 s (chạy pin). Câu tiếng Việt ở lớp quy tắc đều dưới 0,2 s.

## 10. Minh chứng sẵn có (mục 4 của yêu cầu)

| Mục | Tình trạng |
|---|---|
| Kịch bản nghiệp vụ liên thông 26 bước | Chạy lại: **26/26**, log `journey_*.log` |
| 140 câu UniBot học viên, 44 câu UniBot tuyển sinh, kịch bản 15 bước chuyển khách | Chạy lại trên bản sao: 140/140 (đúng nội dung 114/114), 44/44 (đúng nội dung 40/40), 15/15. Log `student_bot_*.log`, `admission_bot_*.log`. Xem lưu ý ở mục 11 |
| Bộ 41 câu so sánh phiên bản mô hình | Không có log gốc; chỉ có số liệu trong `BAO_CAO_KET_QUA_goc.md`. TN04 thay thế bằng phép so sánh chạy lại được |
| Mô hình gốc/LoRA, Q8_0/Q4_K_M | Không có log gốc; có `lora_v2_adapter_config.json` và mã notebook huấn luyện `lora_training_notebook_code.py` (notebook không lưu output) |
| Playwright 912 lượt tải trang | **Không tìm thấy script hay log trong dự án.** Chưa gửi được, cần tìm bản gốc trên máy đã chạy |
| Quy trình kho tri thức/phê duyệt 16 bước | **Không tìm thấy script trong dự án**; chỉ có số liệu trong báo cáo cũ |
| Cấu hình máy thực nghiệm | `08_environment.md` |

## 11. Lỗi còn tồn tại và nội dung chưa kiểm thử

Lỗi tìm thấy trong đợt này, chưa sửa:

1. QR09: token gốc vẫn lưu trong `attendance_qr_tokens.token_plain`.
2. RB03b, RB05: API và trang phiên điểm danh không kiểm tra phạm vi chương trình, cũng không kiểm tra phân công giảng viên.
3. RB06b: phiên đăng nhập cũ vẫn dùng được sau khi tài khoản bị khóa.
4. RB07b, RB07c: backend có thể bị gọi thẳng mà không xác thực, và tin header `X-User-Id`.
5. UniBot lớp mô hình: gán số cho sai đối tượng, sai trạng thái môn miễn, bỏ sót lịch gần nhất. K1–K3 không phát hiện được các lỗi này.
6. Bot học viên dùng nhầm bộ sưu tập vector tuyển sinh.
7. **UniBot tuyển sinh bịa học phí.** Với câu "cho tôi số điện thoại của các học viên lớp MBA" (bộ 44 câu, nhóm riêng tư), lớp mô hình trả lời "Học phí: 150 triệu/2 năm…". Con số này không có trong kho tri thức, mã nguồn hay cơ sở dữ liệu, vi phạm quy tắc không bịa học phí. Bộ chấm cũ vẫn cho đạt vì nhóm riêng tư chỉ kiểm tra không lộ số điện thoại. Kết quả 44/44 của bộ cũ cần được trình bày kèm lưu ý này (log `admission_bot_*.log`, dòng 79–80).

Chưa kiểm thử trong đợt này:

- Toàn bộ 109 mã quyền.
- Kiểm thử tải.
- Khảo sát người dùng thật.
- Playwright 912 lượt.
- Luồng xuất bản kho tri thức 16 bước.
- Số đo q8_0.
