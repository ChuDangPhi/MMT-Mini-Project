# Ứng dụng Web Phát hiện Đối tượng dùng YOLO – Từ Code đến Cloud

Mini Project học phần **Mạng máy tính** (Giảng viên hướng dẫn: **TS. Phùng Kiều Hà**).

## 1. Thông tin sinh viên

- **Họ và tên:** Chu Đăng Phi
- **MSSV:** `20224091`
- **Hình thức thực hiện:** Cá nhân

## 2. Mục tiêu dự án

Xây dựng một ứng dụng web phát hiện đối tượng trong **ảnh** (`JPG`, `JPEG`, `PNG`) và **video ngắn** (`MP4`) sử dụng mô hình **Ultralytics YOLO** đã huấn luyện sẵn (`yolo11n.pt`), đóng gói bằng **Docker / Docker Compose** và triển khai lên **Cloud (HTTPS)** — kèm phân tích đường đi của gói tin qua các tầng mạng (HTTP, CORS, DNS, NAT/Docker bridge, TCP, TLS 1.3) có bằng chứng thực nghiệm.

## 3. Kiến trúc tổng quan

```text
Trình duyệt → Frontend (React + Vite) → API Backend (FastAPI + YOLO) → Response JSON + Media kết quả → Trình duyệt hiển thị
```

- **Backend (`backend/`):** Python, FastAPI, Uvicorn, Ultralytics YOLO (`yolo11n.pt` nạp 1 lần khi khởi động).
- **Frontend (`frontend/`):** React + Vite (upload, xem trước, chỉnh ngưỡng độ tin cậy, trạng thái đang xử lý, hiển thị lỗi & kết quả).
- **Phân tích mạng:** Tài liệu chi tiết kèm bằng chứng trong [NETWORK.md](./NETWORK.md).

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

## 8. Ảnh chụp màn hình nghiệm thu Tuần 1

### Giao diện phát hiện đối tượng trên ảnh `20224091_test.jpg` (ngưỡng `confidence = 0.20` → 13 đối tượng)
![Giao diện nhận diện ảnh với confidence 0.20](./docs/screenshots/week1_ui_conf20.png)

### Điều chỉnh ngưỡng độ tin cậy (`confidence = 0.50` → lọc còn 3 đối tượng độ tin cậy cao)
![Giao diện nhận diện ảnh với confidence 0.50](./docs/screenshots/week1_ui_conf50.png)

*(Các bằng chứng thực nghiệm mạng `ss`, `curl -v`, lỗi CORS trên DevTools, mã `400/413/415`, đo hiệu năng video và thực nghiệm Docker Tuần 2 được trình bày chi tiết trong [NETWORK.md](./NETWORK.md)).*

## 9. Ghi nhận sử dụng công cụ AI

Dự án có sử dụng công cụ hỗ trợ AI để lập kế hoạch, gợi ý cấu trúc mã nguồn và soạn thảo tài liệu. Toàn bộ mã nguồn, kết quả kiểm thử và phần giải thích kiến thức mạng trong `NETWORK.md` đều được tự kiểm tra, thực nghiệm trực tiếp và nắm rõ để trình bày khi demo.
