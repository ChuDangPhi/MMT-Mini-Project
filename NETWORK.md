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
  docker compose ps
  docker network ls | grep yolo-net
  docker network inspect mmt-mini-project_yolo-net
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  - **Tên mạng & Bridge ID:** `mmt-mini-project_yolo-net` — Network ID: `2be8675018e2c0bc917905521247096612afd9dd4cf7cfe1f52cdffffff792dfc` (Driver: `bridge`, Scope: `local`, giao diện switch ảo trên host tương ứng: `br-2be8675018e2`).
  - **Subnet:** `172.21.0.0/16`
  - **Gateway:** `172.21.0.1`
  - **IP container `backend` (`mmt-mini-project-backend-1`):** `172.21.0.2/16` (MAC: `02:42:ac:15:00:02`)
  - **IP container `frontend` (`mmt-mini-project-frontend-1`):** `172.21.0.3/16` (MAC: `02:42:ac:15:00:03`)

  ![Bằng chứng Tuần 2 Câu 1 - docker compose ps và network inspect (phần 1)](./docs/screenshots/week2_q1_network_top.png)
  ![Bằng chứng Tuần 2 Câu 1 - network inspect IP container (phần 2)](./docs/screenshots/week2_q1_network_bottom.jpg)

- **Phân tích:**
  - **Dải địa chỉ Private (chuẩn RFC 1918):**
    - Subnet `172.21.0.0/16` (và 2 địa chỉ `172.21.0.2`, `172.21.0.3`, Gateway `172.21.0.1`) nằm hoàn toàn trong dải địa chỉ riêng **Class B Private `172.16.0.0/12`** (từ `172.16.0.0` đến `172.31.255.255`) theo chuẩn RFC 1918 (bên cạnh `10.0.0.0/8` và `192.168.0.0/16`).
    - Mặt nạ `/16` cho thấy 16 bit đầu (`172.21`) là phần mạng (Network ID) và 16 bit sau dành cho các host/container bên trong cùng subnet bridge `mmt-mini-project_yolo-net` (cho phép cấp tới $2^{16} - 2 = 65,534$ địa chỉ IP nội bộ).
    - Cả hai container có cùng tiền tố `172.21.0.0/16` nên giao tiếp trực tiếp với nhau ở tầng 2 (Ethernet/ARP) thông qua switch ảo `br-2be8675018e2` mà không cần đi qua router ngoài.
  - **Vì sao hai máy khác nhau có thể trùng IP container mà không xung đột:**
    - Địa chỉ thuộc dải RFC 1918 (`172.21.0.2`, `172.21.0.3`) là **IP cục bộ không được định tuyến trực tiếp trên Internet công cộng** — phạm vi hiệu lực của chúng bị cô lập hoàn toàn bên trong mạng bridge cục bộ (`Scope: "local"`) của từng máy host.
    - Khi một container trên máy A gửi gói tin ra mạng ngoài (LAN/Internet), nhân Linux trên máy A thực hiện **SNAT (MASQUERADE)** để thay đổi IP nguồn từ `172.21.0.2` sang địa chỉ IP ngoài của máy A. Do đó máy A và máy B hoàn toàn có thể cùng cấp `172.21.0.2` cho container `backend` mà không bao giờ xảy ra xung đột địa chỉ.

### Câu 2: Docker Embedded DNS (`getent hosts backend`, `/etc/resolv.conf`) & Vì sao `localhost:8000` thất bại trong `frontend`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  docker compose exec frontend getent hosts backend
  docker compose exec frontend cat /etc/resolv.conf
  docker compose exec frontend curl -i http://localhost:8000/health
  docker compose exec frontend curl -i http://backend:8000/health
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  $ docker compose exec frontend getent hosts backend
  172.21.0.2        backend  backend

  $ docker compose exec frontend cat /etc/resolv.conf
  # Generated by Docker Engine.
  nameserver 127.0.0.11
  search fpt
  options edns0 trust-ad ndots:0
  # Based on host file: '/etc/resolv.conf' (internal resolver)
  # ExtServers: [host(127.0.0.53)]

  $ docker compose exec frontend curl -i http://localhost:8000/health
  curl: (7) Failed to connect to localhost port 8000 after 0 ms: Could not connect to server

  $ docker compose exec frontend curl -i http://backend:8000/health
  HTTP/1.1 200 OK
  date: Tue, 29 Dec 2026 03:28:09 GMT
  server: uvicorn
  content-length: 260
  content-type: application/json

  {"status":"ok","model_name":"yolo11n.pt","model_loaded":true,"cors_enabled":true,"allowed_origins":["http://localhost:5173","http://localhost:8080"],"limits":{"max_image_size_mb":10,"max_video_size_mb":20,"max_video_duration_sec":15,"max_video_dimension":720}}
  ```
  ![Bằng chứng Tuần 2 Câu 2 - Docker Embedded DNS và đối chiếu localhost vs backend](./docs/screenshots/week2_q2_dns_localhost.png)

- **Phân tích:**
  - **Tên `backend` được phân giải thành IP nào, bởi DNS server nào (`127.0.0.11`):**
    - Lệnh `getent hosts backend` phân giải tên dịch vụ `backend` thành đúng địa chỉ Private IP **`172.21.0.2`** (khớp hoàn toàn với IP của `mmt-mini-project-backend-1` đã kiểm tra ở Câu 1).
    - Nội dung `/etc/resolv.conf` cho thấy Docker Engine tự động cấu hình **`nameserver 127.0.0.11`** — đây là **Docker Embedded DNS** được bật tự động cho mọi mạng bridge do người dùng định nghĩa (`yolo-net`). Khi nhận truy vấn cho tên dịch vụ nội bộ (`backend`), `127.0.0.11` trả về trực tiếp IP container tương ứng; còn với tên miền ngoài Internet, nó chuyển tiếp lên DNS ngoài của máy host (`ExtServers: [host(127.0.0.53)]`).
  - **Vì sao gọi `http://localhost:8000` từ bên trong container `frontend` lại thất bại (`Could not connect to server` / `Connection refused`):**
    - Mỗi Docker container chạy trong một **Network Namespace tách biệt**, có giao diện loopback `lo` (`127.0.0.1` / `localhost`) **của riêng mình**.
    - Do đó khi gọi `http://localhost:8000/health` từ trong `frontend`, gói tin chỉ đi vòng quanh chính container `frontend` (nơi chỉ có Nginx lắng nghe cổng `80`, không có tiến trình nào lắng nghe cổng `8000`) → nhân Linux lập tức trả `TCP RST` (`curl: (7) Failed to connect ... after 0 ms`).
    - Ngược lại, khi gọi `http://backend:8000/health`, DNS `127.0.0.11` dịch `backend` → `172.21.0.2`, gói tin đi qua card `eth0` và switch ảo `br-2be8675018e2` tới cổng `8000` của container `backend` và nhận về `HTTP/1.1 200 OK`. Đây là lý do trong `frontend/nginx.conf` bắt buộc phải trỏ `proxy_pass` về `http://backend:8000`.

### Câu 3: Vị trí thực thi code React & Vai trò của Nginx Reverse Proxy trong việc xóa lỗi CORS
- **Code React chạy ở đâu?**
  - **Code React chạy hoàn toàn bên trong Trình duyệt (Chrome) của người dùng**, không chạy bên trong container `frontend`.
  - Cụ thể, trên tab Network có thể thấy trình duyệt tải các tệp tĩnh đã đóng gói (`localhost` → `index.html`, `index-Cy_lPYil.js`, `index-BhYqonMQ.css`) từ Nginx về máy người dùng, rồi bộ máy JavaScript (V8) của trình duyệt mới thực thi mã React để vẽ giao diện và phát lệnh `fetch()`.
  - Container `frontend` (chạy `nginx:1.27-alpine`) chỉ đóng vai trò phục vụ tệp tĩnh và làm **Reverse Proxy**.

- **Vì sao cần Nginx chuyển tiếp `/api/` tới `http://backend:8000`?**
  - Vì code React chạy trong **trình duyệt trên máy người dùng (ngoài mạng Docker)**, nên trình duyệt **không thể nhìn thấy** tên DNS nội bộ `backend` hay dải Private IP `172.21.0.2`, và container `backend` cũng cố tình **không mở cổng (`ports`) ra ngoài máy host** để đảm bảo an toàn.
  - Do đó, `frontend/nginx.conf` cấu hình Nginx đứng ở cổng `8080` làm cửa ngõ duy nhất (Reverse Proxy):
    - Mọi request trang web (`/`) → Nginx trả trực tiếp tệp tĩnh từ `/usr/share/nginx/html`.
    - Mọi request API (`/api/`, `/health`, `/docs`) → Nginx đứng bên trong cùng mạng bridge `yolo-net`, nhờ Docker DNS (`127.0.0.11`) phân giải `backend` → `172.21.0.2:8000`, chuyển tiếp request sang FastAPI/Uvicorn, nhận JSON/ảnh kết quả rồi trả ngược về cho trình duyệt.
  - Bằng chứng thực tế trên DevTools: dù dữ liệu JSON (`Content-Length: 690`, `Content-Type: application/json`) được tạo bởi FastAPI/YOLO, nhưng phía trình duyệt chỉ thấy **`Remote Address: [::1]:8080`** và **`Server: nginx/1.27.5`** (thay vì `server: uvicorn` ở cổng `8000` như Tuần 1).

- **Vì sao cách này làm mất lỗi CORS khi chạy cục bộ qua `http://localhost:8080`?**
  - Khi build `frontend/Dockerfile` ở Tuần 2, biến `VITE_API_BASE_URL` được đặt rỗng (`""`), nên code React gọi đường dẫn tương đối `/health`, `/api/detect/image`, `/api/results/...`.
  - Trình duyệt tự ghép đường dẫn tương đối đó với Origin hiện tại thành `http://localhost:8080/health`, `http://localhost:8080/api/detect/image`, `http://localhost:8080/api/results/...`.
  - Như vậy **cả giao diện Frontend lẫn mọi yêu cầu API đều dùng chung duy nhất một Origin `("http", "localhost", 8080)`** (Same-Origin). Theo *Same-Origin Policy*, trình duyệt cho phép JavaScript đọc phản hồi trực tiếp mà không áp dụng cơ chế chặn Cross-Origin — nhờ đó lỗi CORS hoàn toàn biến mất (ngay cả khi tắt `CORS_ENABLED=false` ở Backend).

  ![Bằng chứng Tuần 2 Câu 3 - DevTools xác nhận cùng 1 Origin localhost:8080 qua Nginx Reverse Proxy](./docs/screenshots/week2_q3_nginx_same_origin.jpg)

### Câu 4: Luật `DNAT` trong `iptables` & Thí nghiệm đổi Backend sang lắng nghe `127.0.0.1`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  # Trạng thái mặc định (0.0.0.0:8000) và kiểm tra luật DNAT:
  docker compose exec backend ss -ltnp
  sudo iptables -t nat -L DOCKER -n -v

  # Thí nghiệm tạm đổi backend sang chỉ lắng nghe 127.0.0.1:
  DOCKER_BACKEND_HOST=127.0.0.1 docker compose up -d backend
  docker compose exec backend ss -ltnp
  docker compose ps
  curl -i http://localhost:8080/health

  # Khôi phục lại 0.0.0.0 sau thí nghiệm:
  docker compose up -d backend
  curl -i http://localhost:8080/health
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  - **Trước thí nghiệm (`HOST=0.0.0.0`) & Luật `DNAT` trong bảng `nat` của `iptables`:**
    ```text
    $ docker compose exec backend ss -ltnp
    State   Recv-Q  Send-Q  Local Address:Port   Peer Address:Port  Process
    LISTEN  0       4096    127.0.0.11:35805     0.0.0.0:*
    LISTEN  0       2048    0.0.0.0:8000         0.0.0.0:*          users:(("uvicorn",pid=1,fd=11))

    $ sudo iptables -t nat -L DOCKER -n -v
    Chain DOCKER (2 references)
    pkts bytes target  prot opt in               out source     destination
       0     0 RETURN  all  --  br-2be8675018e2  *   0.0.0.0/0  0.0.0.0/0
       ...
       0     0 DNAT    tcp  --  !br-2be8675018e2 *   0.0.0.0/0  0.0.0.0/0   tcp dpt:8080 to:172.21.0.3:80
    ```
    ![Bằng chứng Tuần 2 Câu 4 - ss 0.0.0.0 và luật DNAT trong iptables](./docs/screenshots/week2_q4_iptables_dnat.png)

  - **Trong thí nghiệm (`DOCKER_BACKEND_HOST=127.0.0.1`):**
    ```text
    $ docker compose exec backend ss -ltnp
    State   Recv-Q  Send-Q  Local Address:Port   Peer Address:Port  Process
    LISTEN  0       2048    127.0.0.1:8000       0.0.0.0:*          users:(("uvicorn",pid=1,fd=11))
    LISTEN  0       4096    127.0.0.11:46397     0.0.0.0:*

    $ docker compose ps
    mmt-mini-project-backend-1   Up 48 seconds (healthy)   8000/tcp
    mmt-mini-project-frontend-1  Up 29 minutes (healthy)   0.0.0.0:8080->80/tcp, [::]:8080->80/tcp

    $ curl -i http://localhost:8080/health
    HTTP/1.1 502 Bad Gateway
    Server: nginx/1.27.5
    ```
    ![Bằng chứng Tuần 2 Câu 4 - Đổi backend sang 127.0.0.1 gây lỗi 502 Bad Gateway](./docs/screenshots/week2_q4_bind_127_502.png)

- **Phân tích:**
  - **So sánh luật `DNAT` của cổng `8080` với bảng NAT/PAT trong bài giảng:**
    - Dòng luật `DNAT tcp -- !br-2be8675018e2 * 0.0.0.0/0 0.0.0.0/0 tcp dpt:8080 to:172.21.0.3:80` tương đương trực tiếp một mục **Port Forwarding (DNAT / Static PAT)** trong bảng NAT:
      - *Cặp (IP/Port ngoài):* `<IP host>:8080` (`tcp dpt:8080`)
      - *Ánh xạ sang cặp (IP/Port trong):* `172.21.0.3:80` (Private IP của container `frontend` và cổng `80` của Nginx).
    - Khi gói TCP đi từ ngoài vào cổng `8080`, nhân Linux sửa địa chỉ đích + cổng đích thành `172.21.0.3:80` trước khi định tuyến qua switch ảo `br-2be8675018e2`, đồng thời lưu trạng thái vào bảng theo dõi kết nối (`conntrack`) để tự đổi ngược IP nguồn khi gói phản hồi đi ra.
    - Trong bảng `DOCKER` **không có bất kỳ luật `DNAT` nào cho cổng `8000`** vì container `backend` chỉ khai báo `expose` chứ không `ports` → cách ly hoàn toàn Backend khỏi truy cập trực tiếp từ bên ngoài.
  - **Kết quả health check & truy cập từ Nginx khi backend chỉ lắng nghe `127.0.0.1`:**
    - Lệnh `ss -ltnp` chứng minh Uvicorn (`pid=1`) đã chuyển từ `0.0.0.0:8000` (nghe trên mọi card mạng gồm cả `lo` và `eth0`) sang **`127.0.0.1:8000`** (chỉ nghe trên giao diện loopback `lo` nội bộ của riêng container `backend`).
    - **Vì sao `docker compose ps` vẫn hiện `(healthy)`?** Vì lệnh `HEALTHCHECK` (`curl -fsS http://127.0.0.1:8000/health`) được Docker thực thi **từ bên trong chính container `backend`** đi qua `lo`, nên vẫn gặp được Uvicorn và báo xanh `healthy`.
    - **Vì sao `curl http://localhost:8080/health` trả `502 Bad Gateway`?** Khi Nginx ở container `frontend` (`172.21.0.3`) chuyển tiếp request tới `http://backend:8000` (`172.21.0.2:8000`), gói tin đi qua switch ảo `br-2be8675018e2` và gõ vào card **`eth0`** (`172.21.0.2`) của `backend`. Vì không có socket nào lắng nghe trên `172.21.0.2:8000`, nhân Linux từ chối kết nối (`Connection refused`) → Nginx không lấy được phản hồi từ upstream nên trả về **`HTTP/1.1 502 Bad Gateway`**. Sau khi khôi phục về `0.0.0.0` (`docker compose up -d backend`), dịch vụ hoạt động `200 OK` trở lại bình thường.

### Câu 5: Bắt gói trên interface bridge (`network/week2.pcapng`) khi upload ảnh `20224091_test.jpg`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  mkdir -p network
  # Kiểm tra interface bridge ảo và 2 cặp dây mạng ảo veth của 2 container:
  ip link show | grep br-2be8675018e2

  # Terminal 1: Bắt gói trực tiếp trên switch ảo br-2be8675018e2
  sudo tcpdump -i br-2be8675018e2 -w network/week2_raw.pcapng

  # Terminal 2: Upload ảnh 20224091_test.jpg qua cổng 8080 (Nginx Reverse Proxy)
  curl -i -F "file=@20224091_test.jpg" http://localhost:8080/api/detect/image

  # Lọc giữ trọn luồng nội bộ mạng bridge (port 80, port 8000, ARP) vào file sạch:
  tcpdump -r network/week2_raw.pcapng -w network/week2.pcapng "net 172.21.0.0/16 and (port 80 or port 8000 or arp)"
  ```
- **File bắt gói đã lọc:** [`network/week2.pcapng`](./network/week2.pcapng) (`199` gói tin, `0 packets dropped`, chứa trọn vẹn 2 chặng TCP + HTTP khi upload ảnh `20224091_test.jpg`).

  ![Bằng chứng Tuần 2 Câu 5 - Bắt gói tcpdump trên br-2be8675018e2 khi upload 20224091_test.jpg](./docs/screenshots/week2_q5_tcpdump_capture.jpg)

- **Phân tích chi tiết các gói tin trong `network/week2.pcapng`:**
  - **Truy vấn DNS cho tên `backend` (vì sao không xuất hiện trên `br-2be8675018e2`):**
    - Trong `network/week2.pcapng` không có gói UDP/53 đi qua `br-2be8675018e2`, vì Docker Embedded DNS lắng nghe tại địa chỉ loopback **`127.0.0.11`** bên trong chính network namespace của container `frontend` (như đã chứng minh ở Câu 2). Do đó quá trình Nginx phân giải `backend → 172.21.0.2` diễn ra cục bộ trên giao diện `lo` của container `frontend` và không đi ra switch ảo `br-2be8675018e2`.
  - **Bắt tay TCP 3 bước (`SYN`, `SYN-ACK`, `ACK`) giữa `frontend` (Nginx `172.21.0.3`) và `backend` (`172.21.0.2:8000`):**
    - Sau khi Gateway (`172.21.0.1:38304`) hoàn tất bắt tay TCP 3 bước với Nginx (`172.21.0.3:80`) lúc `11:00:34.260`, Nginx lập tức mở kết nối TCP thứ hai sang Backend (`172.21.0.2:8000`):
      ```text
      11:00:34.265053 IP 172.21.0.3.57916 > 172.21.0.2.8000: Flags [S],  seq 3877747200, length 0              # 1. SYN
      11:00:34.265085 IP 172.21.0.2.8000 > 172.21.0.3.57916: Flags [S.], seq 385029563, ack 3877747201, len 0  # 2. SYN-ACK
      11:00:34.265105 IP 172.21.0.3.57916 > 172.21.0.2.8000: Flags [.],  ack 1, length 0                       # 3. ACK
      ```
    - Quá trình bắt tay chỉ mất `52 µs` (micro-giây) vì chạy hoàn toàn trong bộ nhớ nhân Linux qua switch ảo.

    ![Wireshark - Bắt tay TCP 3 bước giữa frontend 172.21.0.3 và backend 172.21.0.2:8000](./docs/screenshots/week2_q5_wireshark_handshake.png)
  - **Gói HTTP `POST /api/detect/image` chứa ảnh `20224091_test.jpg` (chuyển tiếp từ Nginx sang Backend):**
    - Ngay sau khi bắt tay xong (`11:00:34.265147`), Nginx gửi HTTP header chuyển tiếp (297 bytes), chèn thêm các header proxy (`X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`) theo đúng cấu hình `frontend/nginx.conf`:
      ```http
      POST /api/detect/image HTTP/1.1
      Host: localhost
      X-Real-IP: 172.21.0.1
      X-Forwarded-For: 172.21.0.1
      X-Forwarded-Proto: http
      Connection: close
      Content-Length: 1288674
      User-Agent: curl/7.68.0
      Accept: */*
      Content-Type: multipart/form-data; boundary=------------------------8b68f7a23972a9ce
      ```
    - Ở gói tiếp theo (`11:00:34.265193`), phần thân `multipart/form-data` hiển thị nguyên văn văn bản rõ:
      `Content-Disposition: form-data; name="file"; filename="20224091_test.jpg"` kèm `Content-Type: image/jpeg` và luồng byte nhị phân ảnh JPEG (`JFIF...`, tổng `1,288,674` bytes chia qua nhiều TCP segment).

    ![Wireshark Follow TCP Stream - HTTP POST /api/detect/image chứa 20224091_test.jpg](./docs/screenshots/week2_q5_wireshark_http_request.png)
  - **Gói HTTP `200 OK` Response JSON dạng văn bản rõ (plaintext):**
    - Sau khi YOLO xử lý xong (~4.78 s), lúc `11:00:39.316587` container `backend` (`172.21.0.2:8000`) trả thẳng HTTP Header (145 bytes) và JSON Body (990 bytes) **không mã hóa (plaintext)** về Nginx (`172.21.0.3:57916`):
      ```http
      HTTP/1.1 200 OK
      date: Tue, 29 Dec 2026 04:00:34 GMT
      server: uvicorn
      content-length: 990
      content-type: application/json
      connection: close

      {"filename":"20224091_test.jpg","width":3072,"height":4096,"confidence_threshold":0.25,"total_objects":7,"counts":{"person":5,"bench":2},"detections":[...],"processing_time_ms":4777.26,"result_filename":"img_b6e131587bdd49b08c970129539635ec.jpg","result_url":"/api/results/img_b6e131587bdd49b08c970129539635ec.jpg"}
      ```
    - Lúc `11:00:39.317135`, Nginx chuyển tiếp phản hồi `HTTP/1.1 200 OK` (1145 bytes) ra `172.21.0.1:38304` rồi hai bên đóng kết nối TCP (`FIN-ACK`).

    ![Wireshark Follow TCP Stream - HTTP 200 OK JSON plaintext từ backend 172.21.0.2:8000](./docs/screenshots/week2_q5_wireshark_http_response.png)
    - **Nhận xét bảo mật (dẫn sang Tuần 3 — HTTPS/TLS):** Vì lưu lượng nội bộ chạy HTTP thuần (không mã hóa), mọi header, tên file `20224091_test.jpg`, byte ảnh và kết quả JSON đều đọc được nguyên văn trên công cụ bắt gói. Khi triển khai lên Internet công cộng (Tuần 3), bắt buộc phải bọc lớp mã hóa **TLS 1.3 (HTTPS)** để bảo vệ dữ liệu trên đường truyền.

---

## Tuần 3: DNS Công khai, TCP & TLS 1.3, HTTPS, CORS trên Cloud, Cold Start & Bắt gói `week3.pcapng`

> Tên miền Render công khai của dự án:
> - **Frontend:** `mmt-yolo-frontend-20224091.onrender.com`
> - **Backend:** `mmt-yolo-backend-20224091.onrender.com`

### Câu 1: Tra cứu DNS công khai (`dig`) cho Frontend và Backend
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  dig mmt-yolo-frontend-20224091.onrender.com
  dig mmt-yolo-backend-20224091.onrender.com
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  $ dig mmt-yolo-frontend-20224091.onrender.com
  ;; ANSWER SECTION:
  mmt-yolo-frontend-20224091.onrender.com. 189 IN CNAME gcp-us-west1-1.origin.onrender.com.
  gcp-us-west1-1.origin.onrender.com.      219 IN CNAME gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net.
  gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net. 218 IN A 216.24.57.18
  gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net. 218 IN A 216.24.57.16
  ;; Query time: 16 msec | SERVER: 127.0.0.53#53 (UDP) | WHEN: Tue Dec 29 14:13:36 +07 2026

  $ dig mmt-yolo-backend-20224091.onrender.com
  ;; ANSWER SECTION:
  mmt-yolo-backend-20224091.onrender.com.  187 IN CNAME gcp-us-west1-1.origin.onrender.com.
  gcp-us-west1-1.origin.onrender.com.      216 IN CNAME gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net.
  gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net. 216 IN A 216.24.57.18
  gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net. 216 IN A 216.24.57.16
  ;; Query time: 0 msec  | SERVER: 127.0.0.53#53 (UDP) | WHEN: Tue Dec 29 14:13:38 +07 2026
  ```
  ![Bằng chứng Tuần 3 Câu 1 - Kết quả dig Frontend và Backend](./docs/screenshots/week3_q1_dig_dns.png)

- **Phân tích:**
  - **Loại bản ghi (`CNAME` & `A`) và giá trị `TTL`:**
    - Cả Frontend và Backend đều trả về `ANSWER: 4` gồm **2 bản ghi `CNAME`** nối tiếp (`mmt-yolo-*.onrender.com` → `gcp-us-west1-1.origin.onrender.com` → `gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net`) và **2 bản ghi `A`** (`216.24.57.18`, `216.24.57.16`).
    - Giá trị `TTL` đếm ngược theo thời gian thực trong bộ nhớ đệm DNS cục bộ (`127.0.0.53`): lúc `14:13:36` là `189s / 219s / 218s` (`Query time: 16 msec`), và đúng 2 giây sau lúc `14:13:38` giảm xuống `187s / 216s / 216s` với `Query time: 0 msec` (trả thẳng từ cache).
  - **Địa chỉ IP trả về là của container hay của Edge Reverse Proxy / Load Balancer của nền tảng? Làm sao biết?**
    - Hai địa chỉ `216.24.57.18` và `216.24.57.16` là **IP của Edge Reverse Proxy / CDN (Render qua Cloudflare)**, không phải IP trực tiếp của container.
    - **Căn cứ chứng minh:** (1) Hai dịch vụ hoàn toàn khác nhau (Frontend Static Site và Backend Docker Container) đều phân giải qua chuỗi `CNAME` kết thúc bằng **`.cdn.cloudflare.net`** và trỏ về **trùng hệt 2 IP `216.24.57.18` & `216.24.57.16`**; (2) Có tới 2 bản ghi `A` (cân bằng tải / dự phòng mức Edge); (3) Khi kết nối HTTP(S), chính lớp Reverse Proxy đọc tên miền từ **TLS SNI** và HTTP header **`Host`** để định tuyến về đúng Static Site hoặc container Backend nội bộ.

### Câu 2: Phân tích bắt tay TLS 1.3, Chứng chỉ & ALPN qua `curl -v https://mmt-yolo-backend-20224091.onrender.com/health`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  curl -sv https://mmt-yolo-backend-20224091.onrender.com/health 2>&1 | grep -v 'bytes data'
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  *   Trying 216.24.57.18:443...
  * Connected to mmt-yolo-backend-20224091.onrender.com (216.24.57.18) port 443 (#0)
  * ALPN, offering h2
  * ALPN, offering http/1.1
  * TLSv1.3 (OUT), TLS handshake, Client hello (1):
  * TLSv1.3 (IN), TLS handshake, Server hello (2):
  * TLSv1.3 (IN), TLS handshake, Encrypted Extensions (8):
  * TLSv1.3 (IN), TLS handshake, Certificate (11):
  * TLSv1.3 (IN), TLS handshake, CERT verify (15):
  * TLSv1.3 (IN), TLS handshake, Finished (20):
  * TLSv1.3 (OUT), TLS change cipher, Change cipher spec (1):
  * TLSv1.3 (OUT), TLS handshake, Finished (20):
  * SSL connection using TLSv1.3 / TLS_AES_256_GCM_SHA384
  * ALPN, server accepted to use h2
  * Server certificate:
  *  subject: CN=onrender.com
  *  start date: Nov 19 21:53:13 2026 GMT
  *  expire date: Feb 17 22:53:10 2027 GMT
  *  subjectAltName: host "mmt-yolo-backend-20224091.onrender.com" matched cert's "*.onrender.com"
  *  issuer: C=US; O=Google Trust Services; CN=WE1
  *  SSL certificate verify ok.
  > GET /health HTTP/2
  < HTTP/2 200
  < date: Tue, 29 Dec 2026 07:59:22 GMT
  < content-type: application/json
  < rndr-id: f435e24e-0d1f-41e0
  < server: cloudflare
  < x-render-origin-server: uvicorn
  < cf-ray: a71743d20c3f5098-HKG
  < alt-svc: h3=":443"; ma=86400
  {"status":"ok","model_name":"yolo11n.pt","model_loaded":true,"cors_enabled":true,"allowed_origins":["https://mmt-yolo-frontend-20224091.onrender.com"],"limits":{"max_image_size_mb":10,"max_video_size_mb":10,"max_video_duration_sec":8,"max_video_dimension":480}}
  ```
  ![Bằng chứng Tuần 3 Câu 2 - curl -sv bắt tay TLS 1.3 và chứng chỉ (phần 1)](./docs/screenshots/week3_q2_curl_tls_top.png)
  ![Bằng chứng Tuần 3 Câu 2 - curl -sv HTTP/2 200 OK và headers (phần 2)](./docs/screenshots/week3_q2_curl_tls_bottom.png)

- **Phân tích:**
  - **Phiên bản TLS:** `TLSv1.3`
  - **Bộ mã (Cipher Suite):** `TLS_AES_256_GCM_SHA384` *(thuật toán mã hóa đối xứng có xác thực AEAD AES-256-GCM kết hợp hàm băm SHA-384, hỗ trợ Forward Secrecy)*.
  - **Tổ chức cấp chứng chỉ (CA — `issuer`):** `Google Trust Services` (`C=US; O=Google Trust Services; CN=WE1`), phát hành chứng chỉ wildcard `*.onrender.com` (`subject: CN=onrender.com`), được `curl` xác thực hợp lệ (`SSL certificate verify ok`) thông qua kho Root CA `/etc/ssl/certs/ca-certificates.crt`.
  - **Thời hạn chứng chỉ:** `Nov 19 21:53:13 2026 GMT` → `Feb 17 22:53:10 2027 GMT` (90 ngày — tự động gia hạn bởi Cloudflare/Render).
  - **Giao thức HTTP thương lượng qua ALPN:** Client đề xuất `h2` và `http/1.1` trong `ClientHello`; server chấp nhận **`h2` (HTTP/2)** (`ALPN, server accepted to use h2`, hỗ trợ ghép kênh tối đa `MAX_CONCURRENT_STREAMS == 256` trên cùng một kết nối TCP). Server đồng thời quảng bá hỗ trợ HTTP/3 (QUIC) qua `alt-svc: h3=":443"; ma=86400`.
  - **Số vòng RTT trước khi byte HTTP đầu tiên được gửi:** Cần **`2 RTT`** (sau khi đã có địa chỉ IP từ DNS):
    1. **RTT 1 — Bắt tay TCP 3 bước:** `SYN` → `SYN-ACK` → `ACK` tới `216.24.57.18:443`.
    2. **RTT 2 — Bắt tay TLS 1.3 (1-RTT handshake):** Client gửi `ClientHello` (kèm SNI, ALPN và khóa chia sẻ Diffie-Hellman) → nhận `ServerHello + Encrypted Extensions + Certificate + CERT verify + Finished`. Ngay sau đó Client gửi `Finished` **kèm luôn** yêu cầu `GET /health HTTP/2` trong cùng lượt gửi mà không cần chờ thêm RTT *(nhanh hơn TLS 1.2 vốn cần 3 RTT)*.

### Câu 3: Vì sao trên Cloud lại phải cấu hình CORS? — Bằng chứng Preflight `OPTIONS` & Header `Access-Control-*`
- **So sánh Tuần 2 vs Tuần 3 — Vì sao trên Cloud lại cần cấu hình CORS?**
  - Ở **Tuần 2**, Nginx trong container `frontend` vừa phát mã tĩnh React vừa làm Reverse Proxy chuyển `/api/` vào `http://backend:8000`, nên trình duyệt chỉ gọi duy nhất một Origin `http://localhost:8080` (**Same-Origin**) → trình duyệt không áp cơ chế chặn CORS.
  - Trên **Cloud (Render)**, Frontend được triển khai dạng **Static Site** tại `https://mmt-yolo-frontend-20224091.onrender.com` còn Backend chạy dạng **Web Service (Docker)** tại `https://mmt-yolo-backend-20224091.onrender.com`. Tuy cùng giao thức `https` và cùng cổng `443`, nhưng **khác Host (subdomain)** nên đây là **hai Origin khác nhau (Cross-Origin)**. Theo *Same-Origin Policy*, trình duyệt buộc phải kiểm tra CORS; do đó Backend bắt buộc bật `CORS_ENABLED=true` với danh sách cho phép chặt chẽ `CORS_ORIGINS=https://mmt-yolo-frontend-20224091.onrender.com` (không dùng `*`).

- **Bằng chứng DevTools (Preflight `OPTIONS` + `POST /api/detect/image` và các header `Access-Control-*`):**
  - Khi upload ảnh `20224091_test.jpg` trên `https://mmt-yolo-frontend-20224091.onrender.com`, do `frontend/src/api.js` đính kèm header tùy chỉnh `X-Client-App: mmt-yolo-web`, yêu cầu trở thành **non-simple request** nên trình duyệt tự động gửi trước một gói **Preflight `OPTIONS`** tới `https://mmt-yolo-backend-20224091.onrender.com/api/detect/image` (`Remote Address: 216.24.57.16:443`):
    - **Request Headers của gói Preflight (`OPTIONS`):**
      - `:method: OPTIONS`, `:path: /api/detect/image`, `:scheme: https`
      - `Origin: https://mmt-yolo-frontend-20224091.onrender.com`
      - `Access-Control-Request-Method: POST` *(hỏi server có cho phép phương thức `POST` không)*
      - `Access-Control-Request-Headers: x-client-app` *(hỏi server có chấp nhận header tùy chỉnh `x-client-app` không)*
    - **Response Headers của gói Preflight (`200 OK`):**
      - `Access-Control-Allow-Origin: https://mmt-yolo-frontend-20224091.onrender.com`
      - `Access-Control-Allow-Methods: GET, POST, OPTIONS`
      - `Access-Control-Allow-Headers: x-client-app`
      - `Access-Control-Max-Age: 600` *(cho phép trình duyệt lưu cache kết quả preflight trong 600 giây để giảm độ trễ cho các lần gọi kế tiếp)*
  - Sau khi Preflight `OPTIONS` trả `200 OK` hợp lệ, trình duyệt mới gửi tiếp gói `POST /api/detect/image` thật, nhận `200 OK` kèm ảnh kết quả `img_2b2a08c8ac1b436b9f...` hiển thị 12 đối tượng (`person: 10`, `bench: 2`, `2.00 s` xử lý server / `6.99 s` toàn trình phía client).

  ![Bằng chứng Tuần 3 Câu 3 - Request Headers gói Preflight OPTIONS trên DevTools](./docs/screenshots/week3_q3_cors_preflight_req.jpg)
  ![Bằng chứng Tuần 3 Câu 3 - Response Headers Access-Control-* của gói Preflight OPTIONS](./docs/screenshots/week3_q3_cors_preflight_res.jpg)

### Câu 4: Đo thời gian các tầng bằng `curl -w` & Phân tích Cold Start (Khởi động nguội)
- **Lệnh thực nghiệm trên Linux (Lần 1 sau khi Backend nghỉ > 15 phút trên Render Free; Lần 2 ngay sau khi Lần 1 hoàn tất):**
  ```bash
  echo "=== Lan 1: Cold Start ==="
  curl -o /dev/null -s -w "HTTP=%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}\n" https://mmt-yolo-backend-20224091.onrender.com/health

  echo "=== Lan 2: Warm ==="
  curl -o /dev/null -s -w "HTTP=%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}\n" https://mmt-yolo-backend-20224091.onrender.com/health
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  === Lan 1: Cold Start ===
  HTTP=200 0.018343 0.041972 0.099179 16.205707 16.210119
  === Lan 2: Warm ===
  HTTP=200 0.017306 0.054048 0.113834 0.385203 0.394591
  ```
  ![Bằng chứng Tuần 3 Câu 4 - Đo Cold Start và Warm bằng curl -w](./docs/screenshots/week3_q4_cold_start.png)

- **Bảng tách thời gian từng giai đoạn (đơn vị: giây):**
  | Giai đoạn | Công thức tách | Lần 1 — Cold Start (s) | Lần 2 — Warm (s) | So sánh |
  | :--- | :--- | :---: | :---: | :--- |
  | **DNS Lookup** | `time_namelookup` | `0.018343` (18.3 ms) | `0.017306` (17.3 ms) | Tương đương |
  | **TCP Handshake** | `time_connect - time_namelookup` | `0.023629` (23.6 ms) | `0.036742` (36.7 ms) | Tương đương (~1 RTT tới HKG) |
  | **TLS 1.3 Handshake** | `time_appconnect - time_connect` | `0.057207` (57.2 ms) | `0.059786` (59.8 ms) | Tương đương |
  | **Chờ Server (TTFB)** | `time_starttransfer - time_appconnect` | **`16.106528`** (**99.36%**) | **`0.271369`** | **Cold chậm gấp ~59.4 lần** |
  | **Tải Body JSON** | `time_total - time_starttransfer` | `0.004412` (4.4 ms) | `0.009388` (9.4 ms) | Rất nhỏ (~261 bytes) |
  | **Tổng (`time_total`)** | `time_total` | **`16.210119` s** | **`0.394591` s** | **Tổng chậm gấp ~41.1 lần** |

- **Kết luận Cold Start làm chậm ở giai đoạn nào:**
  - Số liệu đo chứng minh rõ ràng: **Cold Start chỉ làm chậm duy nhất giai đoạn chờ Server (`time_starttransfer - time_appconnect`)** — tăng vọt từ **`0.271 s`** lên **`16.107 s`** (gấp **~59.4 lần**, chiếm tới **99.36%** tổng thời gian request).
  - Ba giai đoạn đầu (**DNS**, **TCP**, **TLS 1.3**) hoàn tất rất nhanh và gần như không đổi giữa Cold và Warm (`~0.10 s` vs `~0.11 s`) vì kết nối TCP và lớp mã hóa TLS 1.3 đều **kết thúc tại Cloudflare / Render Edge Proxy luôn hoạt động 24/7**.
  - Chỉ sau khi gói HTTP `GET /health` đi qua Edge Proxy vào trong hạ tầng Render, Render mới phải kéo dậy container Backend đang ngủ, khởi chạy tiến trình `uvicorn` và nạp mô hình `yolo11n.onnx` vào RAM (~16 giây, đã được rút ngắn đáng kể nhờ tối ưu `onnxruntime` thay cho PyTorch đầy đủ), khiến đồng hồ chờ byte phản hồi đầu tiên (`time_starttransfer`) kéo dài. Khi container đã thức (Lần 2 — Warm), toàn bộ yêu cầu hoàn tất chỉ trong `0.395 s`.

### Câu 5: Upload file vượt giới hạn & video dài quá mức trên Cloud — FastAPI hay Proxy nền tảng trả lỗi?
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  # 1. Tạo ảnh giả lập 11 MiB (vượt giới hạn 10 MB) và gửi lên Render Cloud:
  dd if=/dev/zero of=/tmp/oversized_cloud_20224091.jpg bs=1M count=11
  curl -i -F "file=@/tmp/oversized_cloud_20224091.jpg" https://mmt-yolo-backend-20224091.onrender.com/api/detect/image

  # 2. Gửi video 10.0s (vượt giới hạn 8s cấu hình trên Render Free):
  curl -i -F "file=@20224091_test_10s.mp4" https://mmt-yolo-backend-20224091.onrender.com/api/detect/video
  ```
- **Bằng chứng (output thực tế trên Ubuntu 20.04):**
  ```text
  # Trường hợp 1: Ảnh 11 MiB > 10 MB
  HTTP/2 413
  date: Tue, 29 Dec 2026 15:59:03 GMT
  content-type: application/json
  cf-cache-status: DYNAMIC
  rndr-id: d7f9282d-ad2d-4ea3
  server: cloudflare
  vary: Accept-Encoding
  x-render-origin-server: uvicorn
  cf-ray: a71a00dc7b9709fc-HKG
  alt-svc: h3=":443"; ma=86400

  {"detail":"Kích thước ảnh vượt quá giới hạn cho phép (10 MB)."}

  # Trường hợp 2: Video 10.0s > 8s
  HTTP/2 400
  date: Tue, 29 Dec 2026 16:00:05 GMT
  content-type: application/json
  cf-cache-status: DYNAMIC
  rndr-id: d18337c9-bda6-42b2
  server: cloudflare
  vary: Accept-Encoding
  x-render-origin-server: uvicorn
  cf-ray: a71a03f24f00bd83-HKG
  alt-svc: h3=":443"; ma=86400

  {"detail":"Thời lượng video (10.0s) vượt quá giới hạn cho phép (8s)."}
  ```
  ![Bằng chứng Tuần 3 Câu 5 - Mã lỗi 413 và 400 trên Render Cloud](./docs/screenshots/week3_q5_cloud_413_400.jpg)

- **Phân tích — Mã lỗi do ứng dụng FastAPI hay do Proxy nền tảng trả về?**
  - **Cả hai mã lỗi (`413` và `400`) đều do ứng dụng FastAPI (Uvicorn) của nhóm trả về**, sau đó đi ngược qua Render/Cloudflare Edge Proxy ra máy người dùng — **KHÔNG phải** do proxy của nền tảng tự chặn.
  - **3 căn cứ chứng minh rõ ràng:**
    1. **Response Headers:** Cả hai đều mang header **`x-render-origin-server: uvicorn`** và **`content-type: application/json`**. Điều này chứng minh yêu cầu đã đi lọt qua Cloudflare Edge Proxy vào tới đúng container Backend Uvicorn (vì trần upload của Cloudflare Free là 100 MB nên file 11 MiB đi qua bình thường). Ngược lại, khi chính Proxy Render/Cloudflare trả lỗi (như khi dịch vụ `no-deploy` hoặc timeout ~100s trả `502`/`504`, hoặc file > 100 MB), response sẽ **không có** `x-render-origin-server: uvicorn` mà có `x-render-routing: ...` và `content-type: text/html; charset=utf-8`.
    2. **Nội dung body lỗi:** Trả về đúng định dạng JSON `{"detail": "..."}` bằng tiếng Việt do chính mã nguồn của nhóm sinh ra (`backend/app/validators.py` đọc stream theo chunk 1 MB chặn `413` khi vượt 10 MB; `backend/app/detector.py` dùng OpenCV đọc siêu dữ liệu thời lượng `10.0s > 8s` rồi trả `400` — lớp Edge Proxy không thể tự đọc thời lượng bên trong file MP4).
    3. **Đối chiếu Log trên Render Dashboard:** Tab **Logs** của dịch vụ `mmt-yolo-backend-20224091` ghi nhận trực tiếp hai dòng log truy cập của Uvicorn cho `POST /api/detect/image → 413` và `POST /api/detect/video → 400`.

### Câu 6: Bắt gói `network/week3.pcapng` khi upload `20224091_test.jpg` lên bản Cloud & So sánh với `week2.pcapng`
- **Lệnh thực nghiệm trên Linux:**
  ```bash
  # Xác định card mạng đang nối Internet: wlx28ee52144f96 (IP cục bộ 192.168.1.120)
  ip route get 1.1.1.1

  # Terminal 1: Bắt gói trên card Wi-Fi (chỉ lọc DNS cổng 53 và 2 IP Render/Cloudflare)
  sudo tcpdump -i wlx28ee52144f96 -w network/week3_raw.pcapng "port 53 or host 216.24.57.16 or host 216.24.57.18"

  # Terminal 2: Phát truy vấn DNS công khai và upload ảnh 20224091_test.jpg lên Cloud HTTPS
  dig @8.8.8.8 mmt-yolo-backend-20224091.onrender.com +short
  curl -i -F "file=@20224091_test.jpg" https://mmt-yolo-backend-20224091.onrender.com/api/detect/image
  ```
  *(Mở `network/week3_raw.pcapng` trong Wireshark, lọc `(dns.qry.name contains "20224091") || (ip.addr == 216.24.57.16 || ip.addr == 216.24.57.18)` còn `1,450` gói liên quan và xuất **File → Export Specified Packets** lưu thành `network/week3.pcapng`).*
- **File bắt gói đã lọc:** [`network/week3.pcapng`](./network/week3.pcapng) *(upload ảnh `20224091_test.jpg` thành công `HTTP/2 200`, 12 đối tượng, `processing_time_ms: 1905.64 ms`)*.

  ![Bằng chứng Tuần 3 Câu 6 - Bắt gói tcpdump và upload 20224091_test.jpg lên Render HTTPS](./docs/screenshots/week3_q6_tcpdump_capture.png)

- **Phân tích các gói tin trong Wireshark:**
  - **Truy vấn DNS cho `mmt-yolo-backend-20224091.onrender.com`:**
    - `No. 21` (`8.107780 s`): `192.168.1.120 → 8.8.8.8` — `DNS Standard query 0x7789 A mmt-yolo-backend-20224091.onrender.com`.
    - `No. 22` (`8.136558 s`): `8.8.8.8 → 192.168.1.120` — `DNS Standard query response` trả về chuỗi CNAME và 2 IP `216.24.57.16`, `216.24.57.18` (thời gian truy vấn ~`28.8 ms`).
  - **Bắt tay TCP 3 bước tới cổng `443`:**
    - `No. 32` (`9.432707 s`): `192.168.1.120 → 216.24.57.16` — `36624 → 443 [SYN] Seq=0 Win=64240 MSS=1460`
    - `No. 34` (`9.462083 s`): `216.24.57.16 → 192.168.1.120` — `443 → 36624 [SYN, ACK] Seq=0 Ack=1` *(RTT tới Cloudflare HKG Edge ~`29.4 ms`)*
    - `No. 35` (`9.462143 s`): `192.168.1.120 → 216.24.57.16` — `36624 → 443 [ACK] Seq=1 Ack=1`
  - **Bắt tay TLS 1.3 (`ClientHello` chứa SNI & `ServerHello`):**
    - `No. 36` (`9.477868 s`): `TLSv1.3 Client Hello` (`583 bytes`). Khi mở rộng `Extension: server_name (len=43) → Server Name Indication extension`, thấy rõ tên miền dạng văn bản rõ: **`Server Name: mmt-yolo-backend-20224091.onrender.com`** (kèm danh sách ALPN `h2`, `http/1.1` và 31 cipher suites). Đây là cơ sở để Edge Proxy Cloudflare (nơi nhiều dịch vụ dùng chung IP `216.24.57.16`) chọn đúng chứng chỉ số `*.onrender.com`.
    - `No. 38` (`9.530796 s`): `216.24.57.16 → 192.168.1.120` — `TLSv1.3 Server Hello, Change Cipher Spec` kèm phần chứng chỉ và bản tin hoàn tất đã được mã hóa.

    ![Wireshark Tuần 3 - DNS, TCP 3-way handshake cổng 443 và ClientHello SNI](./docs/screenshots/week3_q6_wireshark_tls_sni.png)
    ![Wireshark Tuần 3 - Follow TCP Stream toàn bộ dữ liệu HTTP/ảnh/JSON đã bị mã hóa TLS 1.3](./docs/screenshots/week3_q6_wireshark_encrypted_stream.png)

  - **So sánh `week3.pcapng` (Cloud HTTPS) với `week2.pcapng` (Docker HTTP nội bộ) — Người nghe lén trên đường đi còn thấy được gì?**
    | Thành phần gói tin | `week2.pcapng` (HTTP thuần trong Docker) | `week3.pcapng` (HTTPS / TLS 1.3 trên Cloud) |
    | :--- | :--- | :--- |
    | **IP nguồn / đích & Cổng TCP** | Thấy rõ (`172.21.0.3` ↔ `172.21.0.2:8000`) | **Vẫn thấy** (`192.168.1.120` ↔ `216.24.57.16:443`) |
    | **Tên miền đích** | Không đi qua bridge (DNS `127.0.0.11` cục bộ) | **Vẫn thấy** qua truy vấn **DNS** (`No. 21`) và trường **SNI** trong `ClientHello` (`No. 36`) + đề xuất ALPN (`h2/http/1.1`) |
    | **Đường dẫn URL & HTTP Method** | **Lộ toàn bộ** (`POST /api/detect/image`) | **Bị mã hóa hoàn toàn** (chỉ thấy khối `Application Data`) |
    | **Tên file & dữ liệu ảnh** | **Lộ toàn bộ** (`filename="20224091_test.jpg"`, byte `JFIF`) | **Bị mã hóa hoàn toàn** (người nghe lén chỉ ước lượng được tổng dung lượng `~1,301 kB` và thời điểm truyền) |
    | **Kết quả JSON YOLO** | **Lộ toàn bộ** (`200 OK`, `counts`, `bbox`, `result_url`) | **Bị mã hóa hoàn toàn** (chỉ thấy ký tự nhị phân ngẫu nhiên trong Follow TCP Stream) |

    - **Kết luận:** Trên bản Cloud dùng **HTTPS / TLS 1.3**, người nghe lén giữa đường (Wi-Fi công cộng, ISP, router trung gian) **chỉ còn thấy siêu dữ liệu (metadata)**: IP nguồn/đích, cổng `443`, tên miền qua DNS & SNI, giao thức đề xuất ALPN, thời điểm kết nối và kích thước xấp xỉ của lưu lượng (`~1.3 MB`). Toàn bộ nội dung nhạy cảm ở tầng Ứng dụng (đường dẫn API, header, tên file `20224091_test.jpg`, ảnh tải lên và kết quả nhận diện JSON) đều được bảo vệ bí mật và toàn vẹn tuyệt đối.
