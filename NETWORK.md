# Phân tích Mạng máy tính — NETWORK.md

- **Sinh viên :** Chu Đăng Phi
- **MSSV:** `20224091`
- **File ảnh thử nghiệm chuẩn:** `20224091_test.jpg`

---

## Tuần 1: Client-Server, Socket, HTTP, CORS, MIME, Trễ và Thông lượng

### Câu 1: Phân tích HTTP Request/Response bằng `curl -v` và kiểm tra socket bằng `ss -ltnp`
- **Lệnh thực nghiệm:**
  ```bash
  ss -ltnp | grep 8000
  curl -v -F "file=@20224091_test.jpg" http://localhost:8000/api/detect/image
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  $ ss -ltnp | grep 8000
  LISTEN 0      2048         127.0.0.1:8000       0.0.0.0:*    users:(("python",pid=62745,fd=3),("uvicorn",pid=62743,fd=3))

  $ curl -v -F "file=@20224091_test.jpg" http://localhost:8000/api/detect/image
  *   Trying 127.0.0.1:8000...
  * TCP_NODELAY set
  * Connected to localhost (127.0.0.1) port 8000 (#0)
  > POST /api/detect/image HTTP/1.1
  > Host: localhost:8000
  > User-Agent: curl/7.68.0
  > Accept: */*
  > Content-Length: 1288674
  > Content-Type: multipart/form-data; boundary=------------------------727686bea64a7083
  > Expect: 100-continue
  >
  * Mark bundle as not supporting multiuse
  < HTTP/1.1 100 Continue
  * We are completely uploaded and fine
  * Mark bundle as not supporting multiuse
  < HTTP/1.1 200 OK
  < date: Sun, 27 Dec 2026 07:35:23 GMT
  < server: uvicorn
  < content-length: 989
  < content-type: application/json
  <
  * Connection #0 to host localhost left intact
  {"filename":"20224091_test.jpg","width":3072,"height":4096,"confidence_threshold":0.25,"total_objects":7,"counts":{"person":5,"bench":2},"detections":[...],"processing_time_ms":360.89,"result_filename":"img_2868f06761a348f8b2ce64a603a7b2b2.jpg","result_url":"/api/results/img_2868f06761a348f8b2ce64a603a7b2b2.jpg"}
  ```
  ![Bằng chứng Câu 1 - ss và curl -v](./docs/screenshots/week1_q1_curl_ss.png)

- **Phân tích:**
  - **Dòng request (Request line):** `POST /api/detect/image HTTP/1.1` — sử dụng phương thức `POST` để gửi dữ liệu nhị phân lớn lên tài nguyên `/api/detect/image` qua giao thức `HTTP/1.1` trên kết nối TCP vừa thiết lập tới `127.0.0.1:8000`.
  - **Header `Content-Type` (`multipart/form-data` và vai trò của `boundary`):**
    - Giá trị thực tế: `multipart/form-data; boundary=------------------------727686bea64a7083`.
    - `multipart/form-data` cho phép truyền trực tiếp các byte nhị phân thô của ảnh (không phải mã hóa Base64 làm tăng ~33% dung lượng) cùng các trường form khác trong một HTTP body.
    - Chuỗi `boundary` là dấu phân cách ngẫu nhiên duy nhất giữa các phần dữ liệu (`--<boundary>` mở đầu mỗi phần, `--<boundary>--` kết thúc body), giúp thư viện `python-multipart` phía FastAPI tách chính xác tên trường `file`, tên tệp `20224091_test.jpg` và luồng byte ảnh.
  - **`Content-Length`, `Expect: 100-continue` và mã trạng thái phản hồi:**
    - Phía Request: `Content-Length: 1288674` (khoảng 1.29 MB, bao gồm toàn bộ byte ảnh `3072×4096` và phần khung boundary). Vì payload lớn (> 1 KB), `curl` gửi kèm `Expect: 100-continue`; server phản hồi `HTTP/1.1 100 Continue` xác nhận sẵn sàng trước khi client đẩy toàn bộ 1.29 MB body lên đường truyền.
    - Phía Response: Mã trạng thái `HTTP/1.1 200 OK` (xử lý thành công), `content-type: application/json`, `content-length: 989` byte — trả về JSON phát hiện 7 đối tượng (`person`: 5, `bench`: 2) với thời gian xử lý YOLO là `360.89 ms`.
  - **Địa chỉ IP và cổng backend đang lắng nghe:**
    - Lệnh `ss -ltnp | grep 8000` cho thấy socket TCP đang ở trạng thái `LISTEN` tại **`127.0.0.1:8000`** (cổng `8000` trên giao diện loopback nội bộ, chỉ chấp nhận kết nối từ chính máy cục bộ, hàng đợi kết nối backlog `2048`).
    - Có 2 tiến trình cùng giữ descriptor `fd=3` là `uvicorn` (`pid=62743`, tiến trình cha giám sát `--reload`) và `python` (`pid=62745`, tiến trình worker thực thi FastAPI).

### Câu 2: Origin & CORS giữa Frontend (`http://localhost:5173`) và Backend (`http://localhost:8000`)
- **Vì sao là hai origin khác nhau:**
  - Theo chuẩn Web (RFC 6454), một **Origin** được xác định bởi bộ 3 thành phần: `(scheme, host, port)`.
  - Frontend chạy tại `http://localhost:5173` → Origin là `("http", "localhost", 5173)`.
  - Backend chạy tại `http://localhost:8000` → Origin là `("http", "localhost", 8000)`.
  - Dù cùng giao thức `http` và cùng máy chủ `localhost`, nhưng **khác cổng (`5173 ≠ 8000`)**, nên trình duyệt coi đây là **hai Origin khác nhau (Cross-Origin)** và áp dụng chính sách **Same-Origin Policy (SOP)**.

- **Bằng chứng DevTools khi tạm tắt CORS (`CORS_ENABLED=false` trong `.env`):**
  ![Bằng chứng Câu 2 - Lỗi CORS trên DevTools khi Backend vẫn trả 200 OK](./docs/screenshots/week1_q2_cors_error.jpg)
  - **Tab Network:** cả `GET /health` (`api.js:34`) và `POST /api/detect/image` (`api.js:63`) đều hiển thị trạng thái `CORS error`, dung lượng lộ cho trang web là `0.0 kB`, dù request `/api/detect/image` đã chạy trọn `5.55 s` (thời gian gửi ảnh + chạy YOLO phía server).
  - **Tab Console:** Chrome ghi rõ đồng thời hai sự kiện:
    ```text
    GET http://localhost:8000/health net::ERR_FAILED 200 (OK)
    Access to fetch at 'http://localhost:8000/api/detect/image' from origin 'http://localhost:5173' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.
    POST http://localhost:8000/api/detect/image net::ERR_FAILED 200 (OK)
    ```

- **Giải thích vì sao server vẫn trả `200 OK` nhưng trình duyệt báo lỗi:**
  - **CORS là cơ chế bảo vệ do Trình duyệt (Browser) thực thi**, không phải tường lửa chặn request tại server.
  - Yêu cầu `POST /api/detect/image` dùng `Content-Type: multipart/form-data` và không gắn header tùy chỉnh nên theo chuẩn Fetch đây là một **Simple Request** (tương tự `GET /health`). Vì vậy trình duyệt **không gửi gói Preflight (`OPTIONS`)** mà gửi thẳng request tới Backend.
  - Backend (FastAPI + Uvicorn) nhận ảnh, chạy suy luận YOLO hoàn tất và trả về phản hồi `HTTP/1.1 200 OK` như bình thường (chính Console Chrome cũng ghi rõ `200 (OK)`), nhưng vì đã tắt `CORSMiddleware` nên response **thiếu header `Access-Control-Allow-Origin: http://localhost:5173`**.
  - Khi gói `200 OK` về đến trình duyệt, cơ chế **Same-Origin Policy** kiểm tra Response Headers, thấy không có giấy phép cho origin `http://localhost:5173` → trình duyệt **chặn không cho mã JavaScript (`fetch` trong `api.js`) đọc nội dung response**, ném `TypeError` (`net::ERR_FAILED`) và hiển thị lỗi CORS trên Console.
  - Khi bật lại `CORS_ENABLED=true`, FastAPI tự động thêm header `access-control-allow-origin: http://localhost:5173` và `vary: Origin` vào response; trình duyệt xác nhận hợp lệ và cho phép Frontend hiển thị kết quả bình thường.

### Câu 3: Kiểm tra định dạng giả mạo (`.txt` đổi đuôi `.jpg`) và file vượt giới hạn kích thước
- **Lệnh thực nghiệm & output thực tế:**
  1. **Trường hợp 1 — File văn bản `.txt` đổi đuôi thành `.jpg` (`fake_20224091.jpg`, 98 byte):**
     ```bash
     curl -i -F "file=@fake_20224091.jpg" http://localhost:8000/api/detect/image
     ```
     ```text
     HTTP/1.1 415 Unsupported Media Type
     date: Sun, 27 Dec 2026 08:33:14 GMT
     server: uvicorn
     content-length: 143
     content-type: application/json

     {"detail":"Định dạng file không được hỗ trợ hoặc bị giả mạo. Chỉ chấp nhận ảnh JPG, JPEG hoặc PNG hợp lệ."}
     ```
     ![Bằng chứng Câu 3 - curl 415](./docs/screenshots/week1_q3_curl_415.png)
     ![Bằng chứng Câu 3 - UI và DevTools 415](./docs/screenshots/week1_q3_ui_415.png)

  2. **Trường hợp 2 — File vượt quá giới hạn dung lượng (ảnh giả lập 11 MB > 10 MB qua `curl`, và video MP4 thật 49.12 MB > 20 MB qua giao diện Web):**
     ```bash
     dd if=/dev/zero of=/tmp/oversized_20224091.jpg bs=1M count=11
     curl -i -F "file=@/tmp/oversized_20224091.jpg" http://localhost:8000/api/detect/image
     ```
     ```text
     HTTP/1.1 100 Continue

     HTTP/1.1 413 Request Entity Too Large
     date: Sun, 27 Dec 2026 08:34:56 GMT
     server: uvicorn
     content-length: 78
     content-type: application/json

     {"detail":"Kích thước ảnh vượt quá giới hạn cho phép (10 MB)."}
     ```
     ![Bằng chứng Câu 3 - curl 413](./docs/screenshots/week1_q3_curl_413.png)
     ![Bằng chứng Câu 3 - UI và DevTools 413 với video 49.12 MB](./docs/screenshots/week1_q3_ui_413_video.png)

  3. **Trường hợp 3 (bổ sung đối chiếu mã `400`) — Gửi tham số `confidence=1.5` (ngoài khoảng `[0.05, 1.0]`) qua Swagger UI (`/docs`):**
     ```text
     HTTP/1.1 400 Bad Request
     content-length: 101
     content-type: application/json
     date: Sun, 27 Dec 2026 08:36:23 GMT
     server: uvicorn

     {"detail": "Ngưỡng độ tin cậy (confidence) phải nằm trong khoảng từ 0.05 đến 1.0."}
     ```
     ![Bằng chứng Câu 3 - Swagger UI 400](./docs/screenshots/week1_q3_swagger_400.png)

- **Mã trạng thái trả về & lý do lựa chọn (`400`, `413`, `415`):**
  - **`415 Unsupported Media Type` (file `.txt` đổi đuôi `.jpg`):** Không thể tin vào phần mở rộng tên file (`.jpg`) hay header `Content-Type` từ client vì dễ dàng bị giả mạo. Backend (`backend/app/validators.py`) kiểm tra trực tiếp **Magic Bytes** ở đầu dữ liệu nhị phân (JPEG bắt đầu bằng `FF D8 FF`, PNG là `89 50 4E 47 0D 0A 1A 0A`, MP4 có box `ftyp` ở offset 4..7). File `fake_20224091.jpg` không khớp chữ ký ảnh hợp lệ nên trả chuẩn `415` (cả qua `curl` lẫn trên giao diện React chỉ tốn `5 ms`).
  - **`413 Request Entity Too Large` / `Content Too Large` (ảnh > 10 MB hoặc video > 20 MB):** Backend đọc luồng upload theo từng khúc `1 MB` (`CHUNK_SIZE`). Ngay khi tổng số byte vượt trần cho phép (10 MB với ảnh, 20 MB với video), server ngắt luồng ngay lập tức và trả `413` — vừa đúng ngữ nghĩa HTTP (payload quá lớn), vừa bảo vệ RAM không bị tràn khi gặp file rất nặng (như video `49.12 MB` bị chặn chỉ sau `576 ms`).
  - **`400 Bad Request` (dữ liệu/tham số sai ngữ nghĩa):** Dùng cho các lỗi yêu cầu không hợp lệ khác ngoài kích thước và định dạng, cụ thể là tham số `confidence = 1.5` vượt khỏi `[0.05, 1.0]`, file 0 byte, ảnh đúng Magic Bytes nhưng dữ liệu bên trong bị hỏng không giải mã được bằng Pillow, hoặc video vượt quá 15 giây.

### Câu 4: Ước tính thời gian upload video 20 MB so với thời gian xử lý YOLO
- **Tính toán lý thuyết (bỏ qua trễ lan truyền $d_{\text{prop}}$ và overhead TCP/HTTP):**
  - Đổi kích thước tệp $L = 20\text{ MB}$ sang bit (theo chuẩn thập phân SI trong mạng: $1\text{ MB} = 10^6\text{ Bytes}$, $1\text{ Byte} = 8\text{ bits}$):
    $$L = 20 \times 10^6 \times 8 = 160 \times 10^6\text{ bits} = 160\text{ Mb}$$
  - Áp dụng công thức trễ truyền dẫn $d_{\text{trans}} = \frac{L}{R}$:
    - **Đường lên 10 Mb/s:**
      $$d_{\text{trans}} = \frac{160\text{ Mb}}{10\text{ Mb/s}} = \mathbf{16.0\text{ giây}}$$
      *(Nếu tính theo đơn vị nhị phân $20\text{ MiB} = 20 \times 1024^2 \times 8 \approx 167.77\text{ Mb}$ thì là $\approx 16.78\text{ giây}$.)*
    - **Đường lên 100 Mb/s:**
      $$d_{\text{trans}} = \frac{160\text{ Mb}}{100\text{ Mb/s}} = \mathbf{1.6\text{ giây}}$$
      *(Theo đơn vị nhị phân $20\text{ MiB}$ là $\approx 1.68\text{ giây}$.)*

- **Thời gian xử lý YOLO đo thực tế từ response:**
  - **Tệp video thử nghiệm:** `20224091_test_10s.mp4` (cắt 10 giây đầu từ `20224091_test.mp4`, dung lượng `994 KB`, gốc `1920×1080 @ 30 FPS`, được Backend tự động thu nhỏ về `720×404` để xử lý 300 khung hình).
  - **Lệnh thực nghiệm:**
    ```bash
    curl -s -w "\n--- CURL TOTAL TIME: %{time_total}s ---\n" \
      -F "file=@20224091_test_10s.mp4" -F "confidence=0.25" \
      http://localhost:8000/api/detect/video
    ```
  - **Output thực tế từ Backend:**
    ```json
    {
      "filename": "20224091_test_10s.mp4",
      "width": 720,
      "height": 404,
      "fps": 30.0,
      "duration_sec": 10.0,
      "frames_processed": 300,
      "confidence_threshold": 0.25,
      "total_detections": 605,
      "counts": {
        "person": 300,
        "couch": 290,
        "remote": 11,
        "teddy bear": 3,
        "toothbrush": 1
      },
      "processing_time_ms": 57889.81,
      "result_filename": "vid_aef532f589934727a5c14c16f4b96a8f.mp4",
      "result_url": "/api/results/vid_aef532f589934727a5c14c16f4b96a8f.mp4"
    }
    ```
    `--- CURL TOTAL TIME: 57.903111s ---`
  - **Kết quả đo:** Thời gian xử lý phía server (`processing_time_ms` gồm giải mã khung hình + suy luận `yolo11n.pt` trên CPU cho 300 frame + vẽ khung + chuyển mã H.264) là **`57,889.81 ms` ≈ `57.89 giây`** (trung bình ~`193 ms/khung hình`). Tổng thời gian toàn trình qua loopback là `57.90 s` (phần mạng nội bộ chỉ tốn ~`13 ms`).

- **So sánh & kết luận phần nào chiếm nhiều thời gian hơn:**
  | Hạng mục | Thời gian | Tỷ lệ so với xử lý YOLO (10s / 300 frames) |
  | :--- | :---: | :---: |
  | Upload lý thuyết 20 MB @ **100 Mb/s** | **1.6 s** | Nhỏ hơn ~**36.2 lần** |
  | Upload lý thuyết 20 MB @ **10 Mb/s** | **16.0 s** | Nhỏ hơn ~**3.6 lần** |
  | Xử lý YOLO + encode H.264 trên CPU (thực đo 10s, 300 frames) | **57.89 s** | **Chiếm tỷ trọng lớn nhất (Bottleneck)** |

  - **Kết luận:** Trong cấu hình chạy mô hình `yolo11n.pt` trên **CPU**, **thời gian xử lý AI & chuyển mã video (Processing Delay = `57.89 s`) chiếm phần lớn nhất và là nút cổ chai (bottleneck) chính** ở cả hai mức đường truyền 10 Mb/s lẫn 100 Mb/s.
  - Ở mạng 100 Mb/s, upload 20 MB chỉ mất 1.6 s (~2.7% tổng thời gian), còn lại gần như toàn bộ là chờ CPU chạy YOLO. Ở mạng chậm 10 Mb/s, thời gian upload tăng lên 16.0 s kết hợp với ~58 s xử lý khiến tổng thời gian chờ lên tới ~74 s (và với video dài 15 s / 450 frame có thể vượt quá 100 s, dễ gây HTTP timeout ở proxy/trình duyệt).
  - **Ý nghĩa thiết kế:** Thực nghiệm này lý giải trực tiếp vì sao hệ thống phải áp dụng giới hạn video ≤ 20 MB, ≤ 15 giây, resize tối đa 720p (và trong thực tế triển khai có thể tối ưu thêm bằng cách chạy GPU, xuất ONNX/OpenVINO, hoặc xử lý cách khung hình — frame skipping).

---

## Tuần 2: Switch ảo (Bridge), Subnet & Private IP, Docker DNS, Reverse Proxy, NAT/DNAT & Bắt gói `week2.pcapng`

### Câu 1: Kiểm tra mạng Docker Bridge (`docker network inspect`) — Subnet, Gateway và Private IP
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  docker network ls | grep yolo-net
  docker network inspect <tên_mạng_yolo-net>
  ```
- **Bằng chứng (output thực tế):** *(Sẽ điền output thực tế sau khi chạy `docker compose up --build -d` trên máy Linux)*
  - Tên mạng & Bridge ID: *(cập nhật)*
  - Subnet: *(cập nhật, VD: `172.xx.0.0/16`)*
  - Gateway: *(cập nhật, VD: `172.xx.0.1`)*
  - IP container `backend`: *(cập nhật)*
  - IP container `frontend`: *(cập nhật)*
- **Phân tích:**
  - **Dải địa chỉ Private:** *(đối chiếu chuẩn RFC 1918: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)*
  - **Vì sao hai máy khác nhau có thể trùng IP container mà không xung đột:** *(cập nhật)*

### Câu 2: Docker Embedded DNS (`getent hosts backend`, `/etc/resolv.conf`) & Vì sao `localhost:8000` thất bại trong `frontend`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  docker compose exec frontend getent hosts backend
  docker compose exec frontend cat /etc/resolv.conf
  docker compose exec frontend curl -i http://localhost:8000/health
  ```
- **Bằng chứng (output thực tế):** *(Sẽ dán output thực tế từ máy Linux)*
- **Phân tích:**
  - Tên `backend` được phân giải thành IP nào, bởi DNS server nào (`127.0.0.11`): *(cập nhật)*
  - Vì sao gọi `http://localhost:8000` từ bên trong container `frontend` lại thất bại (`Connection refused`): *(cập nhật)*

### Câu 3: Vị trí thực thi code React & Vai trò của Nginx Reverse Proxy trong việc xóa lỗi CORS
- **Code React chạy ở đâu?** *(Trình duyệt của người dùng, không phải trong container `frontend`)*
- **Vì sao cần Nginx chuyển tiếp `/api/` tới `http://backend:8000`?** *(cập nhật)*
- **Vì sao cách này làm mất lỗi CORS khi chạy cục bộ qua `http://localhost:8080`?** *(cập nhật kèm ảnh chụp tab Network trên DevTools cho thấy chỉ 1 origin duy nhất)*

### Câu 4: Luật `DNAT` trong `iptables` & Thí nghiệm đổi Backend sang lắng nghe `127.0.0.1`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  docker compose ps
  sudo iptables -t nat -L -n

  # Thí nghiệm tạm đổi backend sang 127.0.0.1:
  DOCKER_BACKEND_HOST=127.0.0.1 docker compose up -d backend
  docker compose exec backend ss -ltnp
  docker compose ps
  curl -i http://localhost:8080/health

  # Khôi phục lại 0.0.0.0 sau thí nghiệm:
  docker compose up -d backend
  ```
- **Bằng chứng (output thực tế):** *(Sẽ dán output `docker compose ps`, dòng luật `DNAT` trong `iptables`, và `ss -ltnp` trước/sau thí nghiệm)*
- **Phân tích:**
  - So sánh luật `DNAT` của cổng `8080` với bảng NAT/PAT trong bài giảng: *(cập nhật)*
  - Kết quả health check & truy cập từ Nginx khi backend chỉ lắng nghe `127.0.0.1` (giải thích bằng `ss -ltnp`): *(cập nhật)*

### Câu 5: Bắt gói trên interface bridge (`network/week2.pcapng`) khi upload ảnh `20224091_test.jpg`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  mkdir -p network
  # Tìm tên interface bridge (br-<12 ký tự đầu của Network ID>):
  ip link show | grep br-

  # Bắt gói trên bridge trong lúc upload 20224091_test.jpg qua http://localhost:8080 (hoặc curl):
  sudo tcpdump -i br-<id> -w network/week2_raw.pcapng
  ```
  *(Sau khi dừng `tcpdump` bằng `Ctrl+C`, mở `network/week2_raw.pcapng` trong Wireshark, lọc giữ các gói liên quan rồi chọn **File → Export Specified Packets** lưu thành `network/week2.pcapng`).*
- **File bắt gói đã lọc:** [`network/week2.pcapng`](./network/week2.pcapng) *(upload ảnh `20224091_test.jpg` chứa MSSV)*
- **Phân tích & ảnh chụp Wireshark:**
  - Truy vấn DNS cho tên `backend` *(nếu có — hoặc giải thích vì sao DNS `127.0.0.11` chạy nội bộ loopback)*: *(cập nhật)*
  - Bắt tay TCP 3 bước (`SYN`, `SYN-ACK`, `ACK`) giữa `frontend` (Nginx) và `backend` (`:8000`): *(cập nhật)*
  - Gói HTTP `POST /api/detect/image` chứa ảnh `20224091_test.jpg`: *(cập nhật)*
  - Gói HTTP `200 OK` Response JSON dạng văn bản rõ (plaintext): *(cập nhật)*
