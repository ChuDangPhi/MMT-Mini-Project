import { useEffect, useRef, useState } from 'react'
import { API_BASE_URL, ApiError, buildResultUrl, detectMedia, fetchHealth } from './api'

const MODE_CONFIG = {
  image: {
    label: 'Phát hiện trên Ảnh',
    accept: '.jpg,.jpeg,.png,image/jpeg,image/png',
    hint: 'Hỗ trợ JPG, JPEG, PNG — tối đa 10 MB',
  },
  video: {
    label: 'Phát hiện trên Video ngắn',
    accept: '.mp4,video/mp4',
    hint: 'Hỗ trợ MP4 — tối đa 20 MB, thời lượng ≤ 15 giây, xử lý tối đa 720p',
  },
}

function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export default function App() {
  const [mode, setMode] = useState('image')
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [confidence, setConfidence] = useState(0.25)
  const [isLoading, setIsLoading] = useState(false)
  const [isDragging, setIsDragging] = useState(false)
  const [errorInfo, setErrorInfo] = useState(null)
  const [result, setResult] = useState(null)
  const [clientElapsedMs, setClientElapsedMs] = useState(null)

  const [health, setHealth] = useState(null)
  const [healthError, setHealthError] = useState('')
  const fileInputRef = useRef(null)

  const checkBackendHealth = async () => {
    setHealthError('')
    try {
      const data = await fetchHealth()
      setHealth(data)
    } catch (err) {
      setHealth(null)
      setHealthError(err.message)
    }
  }

  useEffect(() => {
    checkBackendHealth()
  }, [])

  // Giải phóng URL tạm của trình duyệt mỗi khi đổi file để tránh rò rỉ bộ nhớ
  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl('')
      return undefined
    }
    const objectUrl = URL.createObjectURL(selectedFile)
    setPreviewUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [selectedFile])

  const handleModeChange = (nextMode) => {
    if (nextMode === mode || isLoading) return
    setMode(nextMode)
    setSelectedFile(null)
    setResult(null)
    setErrorInfo(null)
    setClientElapsedMs(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleFileChosen = (file) => {
    if (!file) return
    setSelectedFile(file)
    setResult(null)
    setErrorInfo(null)
    setClientElapsedMs(null)
  }

  const handleDrop = (event) => {
    event.preventDefault()
    setIsDragging(false)
    if (isLoading) return
    const dropped = event.dataTransfer.files?.[0]
    if (dropped) {
      handleFileChosen(dropped)
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (!selectedFile) {
      setErrorInfo({
        badge: 'Thiếu dữ liệu',
        message: 'Vui lòng chọn một file trước khi gửi nhận diện.',
      })
      return
    }

    setIsLoading(true)
    setErrorInfo(null)
    setResult(null)
    const startedAt = performance.now()

    try {
      const data = await detectMedia(mode, selectedFile, confidence)
      setClientElapsedMs(Math.round(performance.now() - startedAt))
      setResult(data)
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorInfo({
          badge: err.isNetworkOrCors
            ? 'Lỗi Mạng / CORS'
            : `HTTP ${err.status ?? 'Error'}`,
          message: err.message,
        })
      } else {
        setErrorInfo({
          badge: 'Lỗi không xác định',
          message: err?.message || 'Đã xảy ra lỗi khi gọi API.',
        })
      }
    } finally {
      setIsLoading(false)
    }
  }

  const resultMediaUrl = result ? buildResultUrl(result.result_url) : ''
  const currentConfig = MODE_CONFIG[mode]
  const limits = health?.limits
  const modeHint =
    mode === 'image'
      ? `Hỗ trợ JPG, JPEG, PNG — tối đa ${limits?.max_image_size_mb ?? 10} MB`
      : `Hỗ trợ MP4 — tối đa ${limits?.max_video_size_mb ?? 20} MB, thời lượng ≤ ${
          limits?.max_video_duration_sec ?? 15
        } giây, xử lý tối đa ${limits?.max_video_dimension ?? 720}p`

  return (
    <div className="page">
      <header className="topbar">
        <div>
          <span className="eyebrow">Mini Project Mạng máy tính • YOLO Object Detection</span>
          <h1>Phát hiện Đối tượng bằng YOLO</h1>
          <p className="subtitle">
            Frontend (<code>{window.location.origin}</code>) → API Backend (
            <code>{API_BASE_URL || window.location.origin}</code>)
          </p>
        </div>

        <div className="health-box">
          <div className={`status-pill ${health ? 'online' : 'offline'}`}>
            <span className="dot" />
            {health
              ? `Backend Online • ${health.model_name}`
              : 'Backend Offline / Lỗi CORS'}
          </div>
          {health && (
            <div className="health-meta">
              CORS: <strong>{health.cors_enabled ? 'Bật' : 'Tắt'}</strong> • Ảnh ≤{' '}
              {health.limits.max_image_size_mb}MB • Video ≤{' '}
              {health.limits.max_video_size_mb}MB/{health.limits.max_video_duration_sec}s
            </div>
          )}
          {healthError && <div className="health-error">{healthError}</div>}
          <button
            type="button"
            className="btn-ghost"
            onClick={checkBackendHealth}
            disabled={isLoading}
          >
            Kiểm tra /health
          </button>
        </div>
      </header>

      <main className="grid">
        {/* Cột trái: Form tải file, xem trước và cấu hình */}
        <section className="card">
          <div className="tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'image'}
              className={`tab ${mode === 'image' ? 'active' : ''}`}
              onClick={() => handleModeChange('image')}
            >
              Ảnh (JPG / PNG)
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'video'}
              className={`tab ${mode === 'video' ? 'active' : ''}`}
              onClick={() => handleModeChange('video')}
            >
              Video ngắn (MP4)
            </button>
          </div>

          <form onSubmit={handleSubmit} className="upload-form">
            <div
              className={`dropzone ${isDragging ? 'dragging' : ''}`}
              onDragOver={(e) => {
                e.preventDefault()
                setIsDragging(true)
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept={currentConfig.accept}
                hidden
                onChange={(e) => handleFileChosen(e.target.files?.[0])}
              />
              <div className="dropzone-title">
                {selectedFile
                  ? selectedFile.name
                  : `Kéo thả hoặc nhấn để chọn ${mode === 'image' ? 'ảnh' : 'video MP4'}`}
              </div>
              <div className="dropzone-hint">
                {selectedFile
                  ? `Dung lượng: ${formatFileSize(selectedFile.size)} • Nhấn để đổi file khác`
                  : modeHint}
              </div>
            </div>

            {previewUrl && (
              <div className="preview-box">
                <div className="section-label">Xem trước file gốc</div>
                {mode === 'image' ? (
                  <img src={previewUrl} alt="Xem trước ảnh gốc" className="media-preview" />
                ) : (
                  <video src={previewUrl} controls className="media-preview" />
                )}
              </div>
            )}

            <div className="control-row">
              <div className="control-header">
                <label htmlFor="confidence-slider">Ngưỡng độ tin cậy (Confidence)</label>
                <span className="conf-value">{Math.round(confidence * 100)}% ({confidence.toFixed(2)})</span>
              </div>
              <input
                id="confidence-slider"
                type="range"
                min="0.05"
                max="0.95"
                step="0.05"
                value={confidence}
                disabled={isLoading}
                onChange={(e) => setConfidence(parseFloat(e.target.value))}
              />
              <div className="slider-scale">
                <span>0.05 (Nhạy hơn)</span>
                <span>0.50</span>
                <span>0.95 (Chặt hơn)</span>
              </div>
            </div>

            {errorInfo && (
              <div className="alert-error" role="alert">
                <span className="error-badge">{errorInfo.badge}</span>
                <span>{errorInfo.message}</span>
              </div>
            )}

            <button
              type="submit"
              className="btn-primary"
              disabled={!selectedFile || isLoading}
            >
              {isLoading ? (
                <span className="loading-inline">
                  <span className="spinner" />
                  {mode === 'video'
                    ? 'Đang gửi và xử lý từng khung hình YOLO (có thể mất vài chục giây)...'
                    : 'Đang gửi ảnh và chạy suy luận YOLO...'}
                </span>
              ) : (
                `Nhận diện ${mode === 'image' ? 'Ảnh' : 'Video'}`
              )}
            </button>
          </form>
        </section>

        {/* Cột phải: Kết quả trả về từ Backend */}
        <section className="card">
          <div className="result-header">
            <h2>Kết quả phát hiện</h2>
            {result && (
              <a
                href={resultMediaUrl}
                download={result.result_filename}
                className="btn-download"
              >
                Tải kết quả
              </a>
            )}
          </div>

          {!result && !isLoading && (
            <div className="empty-state">
              Chọn một file {mode === 'image' ? 'ảnh' : 'video MP4'} ở khung bên trái rồi nhấn{' '}
              <strong>Nhận diện</strong> để xem khung bao đối tượng, bảng đếm và thời gian xử lý.
            </div>
          )}

          {isLoading && (
            <div className="empty-state">
              <div className="spinner large" />
              <p>Backend đang chạy mô hình <code>{health?.model_name || 'yolo11n.pt'}</code> trên CPU...</p>
            </div>
          )}

          {result && (
            <div className="result-content">
              <div className="metrics">
                <div className="metric-card">
                  <span className="metric-label">Thời gian YOLO (Server)</span>
                  <strong className="metric-value">
                    {result.processing_time_ms >= 1000
                      ? `${(result.processing_time_ms / 1000).toFixed(2)} s`
                      : `${result.processing_time_ms.toFixed(0)} ms`}
                  </strong>
                </div>
                <div className="metric-card">
                  <span className="metric-label">Tổng thời gian (Client)</span>
                  <strong className="metric-value">
                    {clientElapsedMs !== null
                      ? clientElapsedMs >= 1000
                        ? `${(clientElapsedMs / 1000).toFixed(2)} s`
                        : `${clientElapsedMs} ms`
                      : '—'}
                  </strong>
                </div>
                <div className="metric-card">
                  <span className="metric-label">
                    {mode === 'image' ? 'Tổng đối tượng' : 'Khung hình xử lý'}
                  </span>
                  <strong className="metric-value">
                    {mode === 'image'
                      ? result.total_objects
                      : `${result.frames_processed} (${result.duration_sec}s)`}
                  </strong>
                </div>
                <div className="metric-card">
                  <span className="metric-label">Kích thước xuất</span>
                  <strong className="metric-value">
                    {result.width} × {result.height}
                  </strong>
                </div>
              </div>

              <div className="result-media-box">
                {mode === 'image' ? (
                  <img
                    src={resultMediaUrl}
                    alt="Ảnh kết quả đã vẽ khung YOLO"
                    className="media-result"
                  />
                ) : (
                  <video
                    key={resultMediaUrl}
                    src={resultMediaUrl}
                    controls
                    playsInline
                    className="media-result"
                  />
                )}
              </div>

              {/* Bảng đếm tổng hợp */}
              <div className="summary-block">
                <div className="section-label">Thống kê theo lớp đối tượng</div>
                {Object.keys(result.counts || {}).length === 0 ? (
                  <p className="muted">
                    Không phát hiện đối tượng nào ở ngưỡng độ tin cậy {result.confidence_threshold}.
                    Hãy thử hạ ngưỡng confidence xuống thấp hơn.
                  </p>
                ) : mode === 'image' ? (
                  <div className="chips">
                    {Object.entries(result.counts).map(([cls, count]) => (
                      <span key={cls} className="chip">
                        <strong>{cls}</strong>: {count}
                      </span>
                    ))}
                  </div>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Đối tượng</th>
                          <th>Tối đa / 1 khung hình</th>
                          <th>Số khung xuất hiện</th>
                          <th>Tổng lượt phát hiện</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.summary.map((row) => (
                          <tr key={row.class_name}>
                            <td><strong>{row.class_name}</strong></td>
                            <td>{row.max_per_frame}</td>
                            <td>{row.frames_present} / {result.frames_processed}</td>
                            <td>{row.total_detections}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Bảng chi tiết từng đối tượng cho chế độ Ảnh */}
              {mode === 'image' && result.detections?.length > 0 && (
                <div className="summary-block">
                  <div className="section-label">
                    Chi tiết từng đối tượng ({result.detections.length})
                  </div>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Lớp</th>
                          <th>Độ tin cậy</th>
                          <th>Tọa độ [x1, y1, x2, y2]</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.detections.map((item, idx) => (
                          <tr key={`${item.class_name}-${idx}`}>
                            <td>{idx + 1}</td>
                            <td><strong>{item.class_name}</strong></td>
                            <td>
                              <div className="conf-cell">
                                <div className="conf-bar">
                                  <div
                                    className="conf-fill"
                                    style={{ width: `${Math.round(item.confidence * 100)}%` }}
                                  />
                                </div>
                                <span>{(item.confidence * 100).toFixed(1)}%</span>
                              </div>
                            </td>
                            <td className="mono">[{item.bbox.join(', ')}]</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </main>

      <footer className="footer">
        Lưu ý: Mô hình <code>{health?.model_name || 'yolo11n.pt'}</code> (huấn luyện trên 80 lớp COCO) chạy trên CPU và trả kết
        quả mang tính xác suất; vật thể quá nhỏ, mờ hoặc ngoài tập lớp COCO có thể bị bỏ sót hoặc nhận
        nhầm.
      </footer>
    </div>
  )
}
