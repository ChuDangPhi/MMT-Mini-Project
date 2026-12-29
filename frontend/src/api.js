/**
 * Lớp giao tiếp HTTP giữa Frontend (Origin :5173) và Backend (Origin :8000).
 *
 * Tuần 1: VITE_API_BASE_URL = "http://localhost:8000" (Cross-Origin, cần CORS)
 * Tuần 2: VITE_API_BASE_URL = "" (cùng Origin qua Reverse Proxy Nginx)
 * Tuần 3: VITE_API_BASE_URL = "https://<backend-domain>"
 */

const rawBase = import.meta.env.VITE_API_BASE_URL
export const API_BASE_URL = (rawBase === undefined ? 'http://localhost:8000' : rawBase).replace(
  /\/$/,
  '',
)

export function buildResultUrl(resultUrl) {
  if (!resultUrl) return ''
  if (resultUrl.startsWith('http://') || resultUrl.startsWith('https://')) {
    return resultUrl
  }
  return `${API_BASE_URL}${resultUrl}`
}

export class ApiError extends Error {
  constructor(message, { status = null, isNetworkOrCors = false } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.isNetworkOrCors = isNetworkOrCors
  }
}

export async function fetchHealth() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: 'GET',
    })
    if (!response.ok) {
      throw new ApiError(`Backend phản hồi lỗi HTTP ${response.status}`, {
        status: response.status,
      })
    }
    return await response.json()
  } catch (err) {
    if (err instanceof ApiError) throw err
    throw new ApiError(
      'Không thể kết nối tới Backend (server chưa bật hoặc trình duyệt đang chặn CORS).',
      { isNetworkOrCors: true },
    )
  }
}

export async function detectMedia(mode, file, confidence) {
  const endpoint = mode === 'video' ? '/api/detect/video' : '/api/detect/image'

  // Dùng FormData để trình duyệt tự đặt header:
  // Content-Type: multipart/form-data; boundary=----WebKitFormBoundary...
  const formData = new FormData()
  formData.append('file', file)
  formData.append('confidence', String(confidence))

  let response
  try {
    // Gắn header tùy chỉnh X-Client-App để khi gọi Cross-Origin trên Cloud (Tuần 3),
    // trình duyệt tự động gửi Preflight OPTIONS trước POST (phục vụ kiểm tra CORS - Câu 3)
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'POST',
      headers: {
        'X-Client-App': 'mmt-yolo-web',
      },
      body: formData,
    })
  } catch {
    throw new ApiError(
      'Yêu cầu bị chặn bởi trình duyệt (lỗi CORS) hoặc mất kết nối tới Backend. Hãy mở DevTools (F12 → Console / Network) để kiểm tra.',
      { isNetworkOrCors: true },
    )
  }

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    const detail =
      payload?.detail ||
      `Backend từ chối yêu cầu với mã trạng thái HTTP ${response.status}.`
    throw new ApiError(detail, { status: response.status })
  }

  return payload
}
