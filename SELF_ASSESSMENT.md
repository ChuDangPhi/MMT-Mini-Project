# Phần Tự Đánh Giá Cá Nhân — Mini Project Mạng máy tính

- **Họ và tên:** Chu Đăng Phi
- **MSSV:** `20224091`
- **Đề tài:** Ứng dụng web phát hiện đối tượng dùng YOLO – từ code đến cloud

---

## 1. Những công việc đã tự thực hiện (cá nhân 100%)

- **Tuần 1 — Xây dựng ứng dụng Web YOLO & kiểm thử cục bộ:**
  - Thiết kế và triển khai Backend bằng **FastAPI + Ultralytics YOLO (`yolo11n.pt`)**, nạp mô hình một lần duy nhất qua `lifespan`, xây dựng cơ chế kiểm tra đầu vào 3 lớp (giới hạn luồng theo chunk `413`, kiểm tra Magic Bytes `415`, giải mã ảnh/video & kiểm tra tham số `400`), chuyển mã video H.264 tương thích trình duyệt và viết **8 test cases** tự động bằng `pytest`.
  - Xây dựng Frontend bằng **React + Vite** hỗ trợ tải & xem trước ảnh/video, thanh chỉnh ngưỡng độ tin cậy, trạng thái đang xử lý, báo lỗi HTTP/CORS rõ ràng và bảng thống kê đối tượng.
  - Thực nghiệm và ghi nhận bằng chứng cho 4 câu hỏi mạng Tuần 1 (`curl -v`, `ss -ltnp`, thí nghiệm tắt CORS trên DevTools, kiểm thử `400/413/415`, và tính toán so sánh trễ truyền tải với thời gian suy luận YOLO `57.89s`).
- **Tuần 2 — Đóng gói Docker, Nginx Reverse Proxy & Phân tích mạng Container:**
  - Viết `backend/Dockerfile` (tối ưu layer cache, PyTorch CPU giảm dung lượng image, chạy bằng user không phải root `appuser`, lắng nghe `0.0.0.0`), `frontend/Dockerfile` (multi-stage Node → Nginx), `frontend/nginx.conf` (reverse proxy `/api/` và `/health`, cấu hình `client_max_body_size` và `proxy_read_timeout`), `compose.yaml` (mạng bridge `yolo-net`, chỉ publish cổng `8080:80`, health check cho cả 2 container) và `.dockerignore`.
  - Thực hiện đủ 5 thí nghiệm mạng Docker trên Ubuntu 20.04 (`docker network inspect`, `getent hosts backend`, phân tích Same-Origin qua Nginx, đối chiếu luật `DNAT` trong `iptables`, thí nghiệm bind `127.0.0.1` gây lỗi `502 Bad Gateway`, và bắt lọc gói `network/week2.pcapng` trên `br-2be8675018e2` khi upload `20224091_test.jpg`).
- **Tuần 3 — Triển khai Cloud HTTPS trên Render & Phân tích đường đi gói tin Internet:**
  - Triển khai Backend Web Service (Docker) với `/health` check, cấu hình biến môi trường phù hợp gói Free (`512 MB RAM`, `0.1 vCPU`), và Frontend Static Site với CORS chặt chẽ chỉ cho đúng tên miền HTTPS của Frontend.
  - Thực nghiệm đủ 6 câu hỏi mạng Tuần 3 (`dig`, `curl -v` TLS 1.3/ALPN `h2`, chụp Preflight `OPTIONS` và `Access-Control-*`, đo Cold Start `16.21 s` vs Warm `0.39 s` bằng `curl -w`, phân biệt lỗi `413`/`400` của FastAPI qua `x-render-origin-server: uvicorn` với lỗi Edge Proxy, và bắt lọc `network/week3.pcapng` đối chiếu với `week2.pcapng`) cùng sơ đồ kiến trúc đầy đủ giao thức/cổng.

## 2. Những kiến thức và kinh nghiệm cốt lõi học được

- **Hiểu đường đi thực tế của một yêu cầu Web qua đầy đủ các tầng mạng:** Thay vì chỉ học lý thuyết rời rạc trên slide, đồ án giúp mình nhìn tận mắt từng gói tin đi qua **DNS → ARP/Switch ảo (`br-<id>`) → IP/Subnet/NAT (`iptables DNAT`) → TCP 3-way handshake → TLS 1.3 (SNI, ALPN) → HTTP (`multipart/form-data`, `CORS`, `Preflight OPTIONS`)**.
- **Nhận diện rõ ranh giới bảo mật & hiệu năng trong thực tế:**
  - Hiểu bản chất *Same-Origin Policy* do trình duyệt thực thi (tại sao server trả `200 OK` mà trình duyệt vẫn chặn, tại sao Nginx cùng Origin xóa CORS còn tách 2 tên miền trên Cloud lại phải bật CORS).
  - Hiểu sự khác biệt sống còn giữa `127.0.0.1` và `0.0.0.0` bên trong Network Namespace của container (khi `HEALTHCHECK` cục bộ vẫn báo xanh nhưng hệ thống ngoài bị `502 Bad Gateway`).
  - Thấy trực quan giá trị của mã hóa **HTTPS/TLS 1.3** khi so sánh `week2.pcapng` (lộ toàn bộ ảnh và JSON) với `week3.pcapng` (chỉ còn lộ metadata như IP, cổng `443`, tên miền qua DNS/SNI và kích thước gói).
  - Biết cách đo đạc, chỉ ra nút cổ chai thực sự (suy luận CPU `57.89s` và Cold Start trên Cloud Free) và thiết kế giới hạn hợp lý để hệ thống chạy ổn định thay vì nhồi nhét tính năng dễ sập.
