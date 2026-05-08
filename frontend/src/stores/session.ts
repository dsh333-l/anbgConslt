/** 前端会话状态 (zustand)。MVP 占位,后续承载状态机镜像。 */
import { create } from 'zustand'

interface SessionStore {
  sessionId: string | null
  state: string
  setSession: (id: string, state: string) => void
  reset: () => void
}

export const useSessionStore = create<SessionStore>((set) => ({
  sessionId: null,
  state: 'PHOTO_UPLOAD',
  setSession: (sessionId, state) => set({ sessionId, state }),
  reset: () => set({ sessionId: null, state: 'PHOTO_UPLOAD' })
}))
