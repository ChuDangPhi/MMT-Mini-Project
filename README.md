# Ứng dụng Web Phát hiện Đối tượng dùng YOLO – Từ Code đến Cloud

Mini Project học phần **Mạng máy tính** (Giảng viên hướng dẫn: **TS. Phùng Kiều Hà**).

## 1. Thông tin sinh viên

- **Họ và tên:** Chu Đăng Phi
- **MSSV:** `20224091`
- **Hình thức thực hiện:** Cá nhân

## 2. Mục tiêu dự án

Xây dựng một ứng dụng web phát hiện đối tượng trong **ảnh** (`JPG`, `JPEG`, `PNG`) và **video ngắn** (`MP4`) sử dụng mô hình **Ultralytics YOLO** đã huấn luyện sẵn (`yolo11n.pt`), đóng gói bằng **Docker / Docker Compose** và triển khai lên **Cloud (HTTPS)** — kèm phân tích đường đi của gói tin qua các tầng mạng (HTTP, CORS, DNS, NAT/Docker bridge, TCP, TLS 1.3) có bằng chứng thực nghiệm.

## 3. Kiến trúc hệ thống (Từ Code đến Cloud)

```mermaid
flowchart TB
    Dev["Sinh viên (Máy cục bộ)"]
    GH["GitHub Repo (ChuDangPhi/MMT-Mini-Project - main)"]
    DNS["Public DNS Resolver (ISP / 1.1.1.1 / 8.8.8.8)"]
    Browser["Trình duyệt người dùng (Chạy React SPA)"]

    subgraph RenderCloud["Nền tảng Cloud: Render (Free Tier)"]
        Build["Render Auto-Deploy Pipeline (Build Docker & Static Site)"]
        CDN["Render Edge CDN / Static Site (frontend.onrender.com)"]
        Proxy["Render Edge Reverse Proxy / TLS Termination (backend.onrender.com)"]
        HC["Render Health Checker"]
        Backend["Container Backend: FastAPI + Uvicorn (0.0.0.0:$PORT, non-root)"]
        YOLO["Mô hình Ultralytics YOLO (yolo11n.pt - nạp 1 lần trong RAM)"]
    end

    Dev -->|"git push — HTTPS / TCP :443"| GH
    GH -->|"Webhook + Pull source — HTTPS / TCP :443"| Build
    Build -->|"Deploy dist/"| CDN
    Build -->|"Build & Run backend/Dockerfile"| Backend

    Browser -->|"1. Phân giải tên miền (A / CNAME) — DNS UDP :53"| DNS
    Browser -->|"2. Tải HTML/JS/CSS — HTTPS (TLS 1.3 + HTTP/2) / TCP :443"| CDN
    Browser -->|"3. API + Preflight OPTIONS (CORS) — HTTPS (TLS 1.3) / TCP :443"| Proxy
    Proxy -->|"4. Chuyển tiếp nội bộ — HTTP/1.1 / TCP :$PORT"| Backend
    HC -->|"Kiểm tra sống định kỳ — HTTP GET /health / TCP :$PORT"| Backend
    Backend -->|"5. Suy luận ảnh/video — In-process Python Call (RAM CPU)"| YOLO
```

### Luồng tuần tự một yêu cầu phát hiện đối tượng trên Cloud

```mermaid
sequenceDiagram
    autonumber
    participant B as "Trình duyệt (Static Site)"
    participant D as "Public DNS (UDP :53)"
    participant P as "Render Edge Proxy (TCP :443)"
    participant S as "Container FastAPI (0.0.0.0:$PORT)"
    participant Y as "YOLO Model (RAM)"

    B->>D: DNS Query backend.onrender.com
    D-->>B: A/CNAME + TTL (IP của Edge Proxy)
    Note over B,P: RTT 1: TCP 3-way Handshake (:443) | RTT 2: TLS 1.3 Handshake (SNI + ALPN)
    B->>P: HTTPS OPTIONS /api/detect/image (CORS Preflight)
    P->>S: HTTP/1.1 OPTIONS /api/detect/image
    S-->>P: HTTP 200 OK + Access-Control-Allow-Origin
    P-->>B: HTTPS 200 OK
    B->>P: HTTPS POST /api/detect/image (multipart/form-data, 20224091_test.jpg)
    P->>S: HTTP/1.1 POST /api/detect/image
    S->>Y: Validation (413/415/400) -> yolo11n.pt inference (CPU)
    Y-->>S: Bounding boxes, confidence, annotated image
    S-->>P: HTTP 200 OK + JSON
    P-->>B: HTTPS 200 OK (mã hóa TLS 1.3)
```

- **Backend (`backend/`):** Python, FastAPI, Uvicorn, Ultralytics YOLO (`yolo11n.pt` nạp 1 lần khi khởi động).
- **Frontend (`frontend/`):** React + Vite (upload, xem trước, chỉnh ngưỡng độ tin cậy, trạng thái đang xử lý, hiển thị lỗi & kết quả).
- **Phân tích mạng (15 câu hỏi / 3 tuần):** Chi tiết kèm bằng chứng trong [NETWORK.md](./NETWORK.md), kèm file bắt gói [`network/week2.pcapng`](./network/week2.pcapng) và [`network/week3.pcapng`](./network/week3.pcapng).
- **Tự đánh giá cá nhân:** Xem tại [SELF_ASSESSMENT.md](./SELF_ASSESSMENT.md).

## 4. Danh sách API Endpoint (Tuần 1)

| Method | Endpoint | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/health` | Kiểm tra trạng thái dịch vụ và mô hình YOLO đã nạp |
| `POST` | `/api/detect/image` | Nhận ảnh (`JPG`, `JPEG`, `PNG`), trả danh sách đối tượng, độ tin cậy, tọa độ khung, số lượng, thời gian xử lý và URL ảnh đã vẽ khung |
| `POST` | `/api/detect/video` | Nhận video ngắn (`MP4`), xử lý từng khung hình, trả URL video đã vẽ khung và bảng đếm tổng hợp |
| `GET` | `/api/results/{filename}` | Tải/xem ảnh hoặc video kết quả tạm thời |
| `GET` | `/docs` | Tài liệu OpenAPI (Swagger UI) của FastAPI |

## 5. Định dạng hỗ trợ & Giới hạn

- **Ảnh:** `.jpg`, `.jpeg`, `.png` — tối đa **10 MB**.
- **Video:** `.mp4` — tối đa **20 MB**, thời lượng tối đa **15 giây**, độ phân giải xử lý tối đa **720p** (tránh timeout và quá tải RAM/CPU).
- **Lưu ý về mô hình AI:** Sử dụng mô hình pretrained `yolo11n.pt` chạy trên CPU; kết quả nhận diện mang tính xác suất (luôn hiển thị độ tin cậy `confidence`), có thể bỏ sót hoặc nhận diện nhầm vật thể nhỏ/mờ/ngoài tập lớp COCO.

## 6. Cách chạy cục bộ (Linux / WSL2)

> Yêu cầu: **Python ≥ 3.9** (khuyến nghị **Python 3.11**), **Node.js ≥ 18** và **FFmpeg** (để xuất video H.264 tương thích trình duyệt).

### Bước 1: Sao chép file biến môi trường mẫu
```bash
cp .env.example .env
```

### Bước 2: Chạy Backend (FastAPI + YOLO trên `127.0.0.1:8000`)
Nếu máy đã có Python 3.11:
```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install --extra-index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Hoặc tạo nhanh môi trường Python 3.11 độc lập bằng `uv` (phù hợp trên Ubuntu 20.04 mặc định Python 3.8):
```bash
uv venv backend/.venv --python 3.11
uv pip install --python backend/.venv/bin/python --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match torch torchvision
uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
cd backend && source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Chạy bộ kiểm thử tự động Backend (`8/8` test cases):
```bash
cd backend && .venv/bin/pytest -v
```

### Bước 3: Chạy Frontend (React + Vite trên `http://localhost:5173`)
```bash
cd frontend
npm install
npm run dev
```

Truy cập ứng dụng tại `http://localhost:5173` và tài liệu Swagger UI tại `http://127.0.0.1:8000/docs`.

## 7. Cách chạy bằng Docker và Docker Compose (Tuần 2)

> Yêu cầu: **Docker Engine** và **Docker Compose plugin (`docker compose`)** — không cần cài Python hay Node.js trên máy host.

### Kiến trúc đóng gói
```text
Trình duyệt (http://localhost:8080)
  ──► Host NAT (8080:80)
  ──► Container frontend (Nginx :80 — phục vụ React tĩnh & Reverse Proxy /api/, /health)
  ──► Mạng Docker Bridge (yolo-net, DNS 127.0.0.11)
  ──► Container backend (FastAPI + YOLO, non-root, lắng nghe 0.0.0.0:8000, KHÔNG mở cổng ra host)
```

### Bước 1: Tạo file cấu hình môi trường (tùy chọn — nếu bỏ qua sẽ dùng giá trị mặc định)
```bash
cp .env.example .env
```
*(Có thể chỉnh `YOLO_MODEL`, `MAX_IMAGE_SIZE_MB`, `MAX_VIDEO_SIZE_MB`, `DEFAULT_CONFIDENCE`, `FRONTEND_PORT` trong `.env`. Không commit `.env` lên Git).*

### Bước 2: Build và chạy toàn bộ ứng dụng bằng 1 lệnh
```bash
# Chạy trực tiếp xem log trên terminal
docker compose up --build

# Hoặc chạy nền (detached mode)
docker compose up --build -d
```

Sau khi cả hai container báo trạng thái `healthy`, mở trình duyệt tại:
- Ứng dụng Web: `http://localhost:8080`
- Tài liệu API (Swagger UI): `http://localhost:8080/docs`
- Health check: `http://localhost:8080/health`

### Các lệnh vận hành Docker thường dùng
```bash
# Kiểm tra trạng thái container, health check và cổng publish
docker compose ps

# Xem log thời gian thực (tất cả hoặc từng service)
docker compose logs -f
docker compose logs -f backend
docker compose logs -f frontend

# Dừng tạm thời (giữ lại container)
docker compose stop

# Dừng và gỡ container cùng mạng bridge của project
docker compose down

# Dọn dẹp toàn bộ container, network và image cục bộ của project
docker compose down --rmi local --volumes --remove-orphans
```

## 8. Triển khai lên Cloud — Render (Tuần 3)

### URL dịch vụ đang hoạt động
- **Frontend (Static Site):** *(cập nhật sau khi deploy, VD: `https://mmt-yolo-frontend-20224091.onrender.com`)*
- **Backend Health Check:** *(cập nhật sau khi deploy, VD: `https://mmt-yolo-backend-20224091.onrender.com/health`)*
- **Backend OpenAPI Docs:** *(cập nhật sau khi deploy, VD: `https://mmt-yolo-backend-20224091.onrender.com/docs`)*

> **Lưu ý gói miễn phí (Cold Start):** Dịch vụ Backend trên Render Free tự ngủ sau 15 phút không có truy cập; yêu cầu đầu tiên cần ~30–60 giây để khởi động lại container và nạp mô hình YOLO.

### Cấu hình triển khai trên Render Dashboard

1. **Backend — Web Service (Docker):**
   - **Repo / Branch:** `ChuDangPhi/MMT-Mini-Project` / `main` (**Auto-Deploy:** `On Commit`, không dùng CI/CD).
   - **Region:** `Singapore (Southeast Asia)` — **Instance Type:** `Free` (`0.1 CPU`, `512 MB RAM`).
   - **Root Directory:** `backend` (tự dựng từ `backend/Dockerfile`, lắng nghe `0.0.0.0:${PORT}`).
   - **Health Check Path:** `/health`.
   - **Biến môi trường cấu hình trên Dashboard (không lưu trong mã nguồn):**
     | Biến | Giá trị trên Render Free | Mục đích |
     | :--- | :--- | :--- |
     | `YOLO_MODEL` | `yolo11n.pt` | Mô hình nhẹ phù hợp CPU & RAM 512 MB |
     | `DEFAULT_CONFIDENCE` | `0.25` | Ngưỡng độ tin cậy mặc định |
     | `CORS_ENABLED` | `true` | Bật CORS do Frontend và Backend khác tên miền |
     | `CORS_ORIGINS` | `https://<frontend>.onrender.com` | Chỉ cho phép đúng Origin HTTPS của Frontend (không dùng `*`) |
     | `MAX_IMAGE_SIZE_MB` | `10` | Giới hạn kích thước ảnh |
     | `MAX_VIDEO_SIZE_MB` | `10` | Giới hạn kích thước video tránh tràn RAM/timeout cloud |
     | `MAX_VIDEO_DURATION_SEC` | `8` | Giới hạn thời lượng video ngắn trên CPU 0.1 vCPU |
     | `MAX_VIDEO_DIMENSION` | `480` | Thu nhỏ độ phân giải xử lý video để tránh timeout ~100s |
     | `RESULTS_TTL_MINUTES` / `RESULTS_MAX_FILES` | `15` / `20` | Dọn file kết quả trên ổ đĩa tạm (*ephemeral disk*) |
     | `OMP_NUM_THREADS` / `MKL_NUM_THREADS` | `1` / `1` | Hạn chế số luồng PyTorch để ổn định RAM dưới 512 MB |

2. **Frontend — Static Site:**
   - **Root Directory:** `frontend` — **Build Command:** `npm ci && npm run build` — **Publish Directory:** `dist`.
   - **Biến môi trường:** `VITE_API_BASE_URL=https://<backend>.onrender.com`.
   - **Rewrite Rule (SPA):** `/*` → `/index.html` (`Rewrite`).

### Giới hạn thực tế trên Cloud & Tối ưu đã áp dụng
- **Giới hạn gói Render Free:** Chỉ có CPU chia sẻ (`0.1 vCPU`), RAM `512 MB`, khởi động nguội (*Cold Start*) sau 15 phút nghỉ, ổ đĩa tạm mất dữ liệu khi container khởi động lại, và giới hạn timeout proxy (~100 giây).
- **Tối ưu ổn định đã tích hợp (`backend/Dockerfile` Multi-stage + ONNX Runtime):**
  - Giai đoạn 1 (`exporter`) dùng thư viện **Ultralytics** xuất chính thức trọng số pretrained `yolo11n.pt` sang định dạng `yolo11n.onnx` (640×640).
  - Giai đoạn 2 (`runtime`) chạy suy luận trực tiếp bằng **`onnxruntime`** (không mang PyTorch/Matplotlib vào container), tắt CPU memory arena, giới hạn 1 luồng (`OMP/OPENBLAS/FFmpeg = 1`) và khóa tuần tự suy luận (`threading.Lock`) → giảm dung lượng image từ ~1.5 GB xuống ~350 MB, giảm RAM runtime từ >500 MB (dễ OOM) xuống ~130 MB, tăng tốc suy luận CPU 3–4 lần và giảm đáng kể thời gian Cold Start.
- **Hướng cải tiến tiếp theo:**
  1. Xử lý cách khung hình (*frame skipping*) hoặc lượng tử hóa INT8 để tăng tốc video dài hơn trên CPU.
  2. Tách luồng xử lý video thành **tác vụ nền bất đồng bộ (Job Queue + Polling/WebSocket)** để tránh timeout HTTP.
  3. Dùng máy chủ có **GPU** hoặc gói cloud luôn thức (*always-on*) kết hợp lưu trữ đối tượng (S3/R2) thay cho ổ đĩa tạm.

### Cách triển khai lại phiên bản cũ (Rollback) khi bản mới bị lỗi
- **Cách 1 — Rollback trực tiếp trên Render Dashboard (nhanh nhất):** Vào dịch vụ (Backend hoặc Frontend) → tab **Events / Deploys** → chọn bản triển khai thành công gần nhất trước đó → bấm **Rollback to this deploy**.
- **Cách 2 — Hoàn tác bằng Git:** Chạy `git revert <commit_lỗi> && git push origin main` để Render Auto-Deploy tự xây dựng lại phiên bản ổn định từ nhánh `main`.

## 9. Ảnh chụp màn hình nghiệm thu

### Giao diện phát hiện đối tượng trên ảnh `20224091_test.jpg` (ngưỡng `confidence = 0.20` → 13 đối tượng)
![Giao diện nhận diện ảnh với confidence 0.20](./docs/screenshots/week1_ui_conf20.png)

### Điều chỉnh ngưỡng độ tin cậy (`confidence = 0.50` → lọc còn 3 đối tượng độ tin cậy cao)
![Giao diện nhận diện ảnh với confidence 0.50](./docs/screenshots/week1_ui_conf50.png)

*(Toàn bộ bằng chứng thực nghiệm mạng của cả 3 tuần được trình bày chi tiết trong [NETWORK.md](./NETWORK.md)).*

## 10. Ghi nhận sử dụng công cụ AI

Dự án có sử dụng công cụ hỗ trợ AI để lập kế hoạch, gợi ý cấu trúc mã nguồn và soạn thảo tài liệu. Toàn bộ mã nguồn, kết quả kiểm thử và phần giải thích kiến thức mạng trong `NETWORK.md` đều được tự kiểm tra, thực nghiệm trực tiếp và nắm rõ để trình bày khi demo.
