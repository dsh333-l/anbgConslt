/** 后端 API 客户端 (Taro.request 跨端)。dev 环境通过 webpack 代理 /api -> 8000。 */
import Taro from '@tarojs/taro'

const BASE = process.env.TARO_APP_API_BASE || ''

export interface StartSessionResponse {
  session_id: string
  state: string
  assistant_reply: string
}

export interface UploadImageResponse {
  image_url: string
  cv_task_id?: string
  cv_status?: 'pending' | 'done' | 'failed'
  cv_result?: CvResult | null
}

export interface CvResult {
    shape: string
    scene: string
    estimated_aspect: number | null
    suggested_width_cm?: number | null
    suggested_height_cm?: number | null
    confidence?: number | null
    observations?: string[]
    needs_user_measurement?: boolean
}

export interface UploadStatusResponse {
  status: 'pending' | 'done' | 'failed'
  cv_result?: CvResult | null
  message?: string | null
}

export interface ChatMessageRequest {
  session_id: string
  current_state: string
  user_input?: string
  payload?: Record<string, unknown>
}

export interface ChatMessageResponse {
  assistant_reply: string
  next_state: string
  ui_payload: Record<string, any> | null
  profile_updates: Record<string, unknown>
}

export interface RenderStatusResponse {
  status: 'pending' | 'done' | 'failed'
  image_url?: string
  message?: string
  raw_status?: string
}

async function request<T>(
  method: 'GET' | 'POST',
  path: string,
  data?: unknown
): Promise<T> {
  const res = await Taro.request<T>({
    url: `${BASE}${path}`,
    method,
    data,
    header: { 'content-type': 'application/json' }
  })
  if (res.statusCode >= 400) {
    throw new Error(`HTTP ${res.statusCode}`)
  }
  return res.data
}

export const api = {
  startSession: () => request<StartSessionResponse>('POST', '/api/session/start'),
  uploadImage: async (filePath: string): Promise<UploadImageResponse> => {
    const res = await Taro.uploadFile({
      url: `${BASE}/api/upload/image`,
      filePath,
      name: 'file'
    })
    if (res.statusCode >= 400) {
      throw new Error(`HTTP ${res.statusCode}`)
    }
    const data = normalizeUploadResponse(res.data)
    if (!data?.image_url || (!data.cv_result && !data.cv_task_id)) {
      throw new Error('invalid_upload_response')
    }
    return data
  },
  chatMessage: (req: ChatMessageRequest) =>
    request<ChatMessageResponse>('POST', '/api/chat/message', req),
  renderStatus: (taskId: string) =>
    request<RenderStatusResponse>('GET', `/api/render/status/${taskId}`),
  uploadStatus: (taskId: string) =>
    request<UploadStatusResponse>('GET', `/api/upload/status/${taskId}`),
  submitLead: (req: {
    session_id: string
    phone?: string
    wechat?: string
  }) =>
    request<{ ok: boolean }>('POST', '/api/lead/submit', req)
}

function normalizeUploadResponse(raw: unknown): UploadImageResponse | null {
  if (!raw) return null
  const parsed = parseMaybeJson(raw)
  if (isUploadImageResponse(parsed)) return parsed

  if (parsed && typeof parsed === 'object') {
    const nested = (parsed as Record<string, unknown>).data
    const nestedParsed = parseMaybeJson(nested)
    if (isUploadImageResponse(nestedParsed)) return nestedParsed
  }
  return null
}

function parseMaybeJson(value: unknown): unknown {
  if (typeof value !== 'string') return value
  try {
    return JSON.parse(value)
  } catch {
    return value
  }
}

function isUploadImageResponse(value: unknown): value is UploadImageResponse {
  if (!value || typeof value !== 'object') return false
  const data = value as Record<string, unknown>
  return typeof data.image_url === 'string' && (Boolean(data.cv_result) || typeof data.cv_task_id === 'string')
}
