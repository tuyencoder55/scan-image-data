# HƯỚNG DẪN SỬ DỤNG TOOL AI ĐỌC HÌNH ẢNH & ĐIỀN GOOGLE SHEET

Tool AI tự động nhận diện danh sách tác vụ từ hình ảnh (phần mềm in ấn, CTP, RIP, quản lý công việc), trích xuất 2 cột:
- **任务名称** (Tên tác vụ)
- **开始时间** (Thời gian bắt đầu)
- **Nhận diện gạch ngang:** Tự động gạch ngang (`line-through`) và **tô đỏ** (`#FCE8E6` nền đỏ + `#C5221F` chữ đỏ) cho các dòng/ô có nội dung bị gạch ngang.

---

## 🚀 Cách khởi động Tool nhanh nhất

Nhấp đúp chuột vào file **`run_tool.bat`**. 
Trình duyệt web sẽ tự động mở ra giao diện sử dụng tại địa chỉ: `http://localhost:8501`.

---

## 📋 Bước chuẩn bị (Chỉ làm 1 lần duy nhất)

### 1. Lấy Gemini API Key (Miễn phí)
1. Truy cập [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Đăng nhập tài khoản Google và bấm **"Create API key"**.
3. Sao chép API key và dán vào ô **Gemini API Key** trên giao diện tool.

---

### 2. Kết nối Google Sheet qua Google Apps Script (Cách dễ nhất - 1 phút)
Không cần tạo dự án Google Cloud hay tải file credentials phức tạp:

1. Mở trang **Google Sheet** của bạn (hoặc tạo một trang tính mới).
2. Trên thanh menu trên cùng, bấm: **Tiện ích mở rộng (Extensions)** ➜ **Apps Script**.
3. Xóa hết code mặc định trong file `Mã.gs` (Code.gs).
4. Mở file [google_apps_script.js](file:///d:/convertdata/google_apps_script.js) trong thư mục này, copy toàn bộ nội dung và dán vào Apps Script.
5. Bấm biểu tượng **Lưu (Save / Ctrl+S)**.
6. Bấm nút màu xanh **Triển khai (Deploy)** ở góc trên bên phải ➜ Chọn **Tổ chức triển khai mới (New deployment)**.
7. Bấm vào biểu tượng bánh răng bên cạnh mục *Chọn loại* ➜ Chọn **Ứng dụng web (Web app)**:
   - **Mô tả:** Tool AI
   - **Thực thi dưới dạng (Execute as):** Tôi (email của bạn)
   - **Người có quyền truy cập (Who has access):** Bất kỳ ai (Anyone) *(Bắt buộc chọn cái này để tool gửi được dữ liệu)*
8. Bấm nút **Triển khai (Deploy)** ➜ Cấp quyền truy cập nếu Google hỏi.
9. Sao chép **URL ứng dụng web (Web app URL)** và dán vào ô **URL Web App Google Apps Script** trên Tool.
10. Bấm **"Lưu cấu hình"** trên thanh bên trái. Lần sau mở tool sẽ tự nhớ, không cần nhập lại!

---

## 💻 Hướng dẫn sử dụng Tool

1. Mở tool bằng **`run_tool.bat`**.
2. Kéo thả file ảnh chụp màn hình vào ô tải ảnh.
3. Bấm **"🚀 Bắt đầu đọc hình ảnh bằng AI"**.
4. AI sẽ bóc tách dữ liệu và hiển thị bảng kết quả:
   - Bạn có thể chỉnh sửa lại chữ hoặc tick/bỏ tick ô "Bị gạch ngang" trực tiếp trên bảng nếu muốn.
5. Bấm nút **"📤 Ghi dữ liệu vào Google Sheet"**.
6. Mở Google Sheet lên và xem kết quả được điền tự động ngay tức thì!
