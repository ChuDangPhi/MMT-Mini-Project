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

## 4. Danh sách API Endpoint (Dự kiến Tuần 1)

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

> *(Sẽ cập nhật đầy đủ câu lệnh chi tiết và ảnh chụp màn hình sau khi hoàn thiện code Backend & Frontend trên Linux).*

### Sao chép file biến môi trường mẫu
```bash
cp .env.example .env
```

### Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

## 7. Ảnh chụp màn hình

- *(Sẽ bổ sung sau khi chạy nghiệm thu Tuần 1).*

## 8. Ghi nhận sử dụng công cụ AI

Dự án có sử dụng công cụ hỗ trợ AI để lập kế hoạch, gợi ý cấu trúc mã nguồn và soạn thảo tài liệu. Toàn bộ mã nguồn, kết quả kiểm thử và phần giải thích kiến thức mạng trong `NETWORK.md` đều được tự kiểm tra, thực nghiệm trực tiếp và nắm rõ để trình bày khi demo.
