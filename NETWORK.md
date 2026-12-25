# Phân tích Mạng máy tính — NETWORK.md

- **Sinh viên thực hiện:** Chu Đăng Phi
- **MSSV:** `20224091`
- **File ảnh thử nghiệm chuẩn:** `20224091_test.jpg`

---

## Tuần 1: Client-Server, Socket, HTTP, CORS, MIME, Trễ và Thông lượng

### Câu 1: Phân tích HTTP Request/Response bằng `curl -v` và kiểm tra socket bằng `ss -ltnp`
- **Lệnh thực nghiệm:**
  ```bash
  curl -v -F "file=@20224091_test.jpg" http://localhost:8000/api/detect/image
  ss -ltnp | grep 8000
  ```
- **Bằng chứng (output lệnh):** *(Sẽ dán kết quả thực tế từ máy Linux)*
- **Phân tích:**
  - Dòng request (Request line): *(cập nhật)*
  - Header `Content-Type` (`multipart/form-data` và vai trò của `boundary`): *(cập nhật)*
  - `Content-Length` và mã trạng thái phản hồi: *(cập nhật)*
  - Địa chỉ IP và cổng backend đang lắng nghe: *(cập nhật)*

### Câu 2: Origin & CORS giữa Frontend (`http://localhost:5173`) và Backend (`http://localhost:8000`)
- **Vì sao là hai origin khác nhau:** *(cập nhật)*
- **Bằng chứng DevTools khi tạm tắt CORS:** *(chèn ảnh chụp màn hình)*
- **Giải thích vì sao server vẫn trả `200 OK` nhưng trình duyệt báo lỗi:** *(cập nhật)*

### Câu 3: Kiểm tra định dạng giả mạo (`.txt` đổi đuôi `.jpg`) và file vượt giới hạn kích thước
- **Lệnh thực nghiệm:** *(cập nhật `curl -i` cho 2 trường hợp)*
- **Mã trạng thái trả về & lý do lựa chọn (`400`, `413`, `415`):** *(cập nhật)*

### Câu 4: Ước tính thời gian upload video 20 MB so với thời gian xử lý YOLO
- **Tính toán lý thuyết (bỏ qua trễ lan truyền):**
  - Đường lên 10 Mb/s: *(cập nhật)*
  - Đường lên 100 Mb/s: *(cập nhật)*
- **Thời gian xử lý YOLO đo thực tế từ response:** *(cập nhật)*
- **So sánh & kết luận phần nào chiếm nhiều thời gian hơn:** *(cập nhật)*
