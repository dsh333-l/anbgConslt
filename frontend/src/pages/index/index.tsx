/**
 * 主对话流页面: 完整状态机驱动的 UI。
 * 后端 /api/chat/message 返回 next_state + ui_payload,前端按 state 渲染对应卡片。
 */
import { useEffect, useState } from 'react'
import { View, Text, Button, ScrollView, Image } from '@tarojs/components'
import Taro from '@tarojs/taro'

import { api, ChatMessageResponse, UploadImageResponse } from '../../api/client'
import { useSessionStore } from '../../stores/session'
import ChatBubble from '../../components/ChatBubble'
import PhotoUpload from '../../components/PhotoUpload'
import ConsultationForm, { ConsultationAnswerPayload, ConsultationTurn } from '../../components/ConsultationForm'
import SizeInput from '../../components/SizeInput'
import SashLayoutCard, { SashLayoutOption } from '../../components/SashLayoutCard'
import WindowTypeCard, { WindowTypeOption } from '../../components/WindowTypeCard'
import QuoteCard, { Quote } from '../../components/QuoteCard'
import StyleSelector, { StyleOption, FrameColor } from '../../components/StyleSelector'
import RenderResult from '../../components/RenderResult'
import LeadForm from '../../components/LeadForm'
import TypingIndicator from '../../components/TypingIndicator'
import './index.css'

type Msg =
  | { kind: 'assistant'; text: string }
  | { kind: 'user'; text: string }

export default function Index() {
  const { sessionId, state, setSession } = useSessionStore()
  const [messages, setMessages] = useState<Msg[]>([])
  const [uiPayload, setUiPayload] = useState<Record<string, any> | null>(null)
  const [started, setStarted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [scrollTop, setScrollTop] = useState(0)

  // 让滚动跟到最新一条
  useEffect(() => {
    setScrollTop((t) => t + 9999)
  }, [messages.length, uiPayload, state])

  const start = async () => {
    setBusy(true)
    try {
      const r = await api.startSession()
      setSession(r.session_id, r.state)
      setMessages([{ kind: 'assistant', text: r.assistant_reply }])
      setUiPayload(null)
      setStarted(true)
    } catch {
      Taro.showToast({ title: '后端连接失败', icon: 'none' })
    } finally {
      setBusy(false)
    }
  }

  const advance = async (
    payload: Record<string, unknown>,
    userMsg?: string
  ): Promise<ChatMessageResponse | null> => {
    const activeSession = useSessionStore.getState()
    if (!activeSession.sessionId) {
      Taro.showToast({ title: '会话已失效,请重新开始', icon: 'none' })
      return null
    }
    setBusy(true)
    try {
      if (userMsg) setMessages((m) => [...m, { kind: 'user', text: userMsg }])
      const r = await api.chatMessage({
        session_id: activeSession.sessionId,
        current_state: activeSession.state,
        payload,
      })
      setMessages((m) => [...m, { kind: 'assistant', text: r.assistant_reply }])
      setUiPayload(r.ui_payload)
      setSession(activeSession.sessionId, r.next_state)
      return r
    } catch (err) {
      const message = String(err || '')
      const title = message.includes('HTTP 404')
        ? '会话已失效,请刷新'
        : '请求失败'
      Taro.showToast({ title, icon: 'none' })
      return null
    } finally {
      setBusy(false)
    }
  }

  // 各状态下的交互处理。
  const onPhotoDone = async (resp: UploadImageResponse) => {
    const result = await advance(
      { image_url: resp.image_url, cv_result: resp.cv_result },
      '已上传洞口照片'
    )
    if (!result) throw new Error('chat_message_failed')
  }
  const onConsultationAnswer = async (answer: ConsultationAnswerPayload) => {
    const result = await advance(
      { question_id: answer.question_id, answer: answer.answer },
      formatConsultationAnswer(answer.answer)
    )
    if (!result) throw new Error('consultation_failed')
  }
  const onSizeDone = async (size: { width_cm: number; height_cm: number }) => {
    const result = await advance(size, `${size.width_cm} × ${size.height_cm} cm`)
    if (!result) throw new Error('size_confirm_failed')
  }
  const onSashLayoutPicked = async (layoutId: string) => {
    const name = (uiPayload?.options as SashLayoutOption[] | undefined)?.find((o) => o.id === layoutId)?.name || layoutId
    await advance({ layout_id: layoutId }, `选 ${name}`)
  }
  const onTypePicked = async (typeId: string) => {
    const name = (uiPayload?.options as WindowTypeOption[] | undefined)?.find((o) => o.id === typeId)?.name || typeId
    await advance({ type_id: typeId }, `选 ${name}`)
  }
  const onQuoteDecision = async (decision: 'accept' | 'reconsider') => {
    await advance(
      { decision },
      decision === 'accept' ? '价格 OK,安排量尺' : '想换一款看看'
    )
  }
  const onStyleDone = async (sel: { decoration_style: string; frame_color_pref: string | null }) => {
    await advance(
      sel,
      `${sel.decoration_style}${sel.frame_color_pref ? ' · ' + sel.frame_color_pref : ''}`
    )
  }
  const onRenderAction = async (action: 're_render' | 'switch_style' | 'continue', imageUrl?: string | null) => {
    const actionText = {
      continue: '就这版,计算报价',
      re_render: '不满意重新生成',
      switch_style: '切换风格',
    }[action]
    await advance(
      { action, render_image_url: imageUrl || undefined },
      actionText
    )
  }
  const onLeadSubmit = async (info: { phone?: string; wechat?: string }) => {
    if (sessionId) {
      try { await api.submitLead({ session_id: sessionId, ...info }) } catch {}
    }
    await advance(info, info.phone ? `电话:${info.phone}` : `微信:${info.wechat}`)
  }

  return (
    <View className='page-chat'>
      <View className='topbar'>
        <Text className='serif topbar-title'>安贝格门窗 · AI 咨询顾问</Text>
      </View>

      {!started ? (
        <View className='hero'>
          <Text className='serif hero-title'>拍一张洞口照片,我帮您出方案</Text>
          <Text className='hero-sub'>AI 需求分析 · 选窗型 · 渲效果图 · 最后报价</Text>
          <Button className='btn btn-primary' loading={busy} onClick={start} style={{ marginTop: '40px' }}>
            开始咨询
          </Button>
        </View>
      ) : (
        <ScrollView
          className='stream'
          scrollY
          scrollWithAnimation
          scrollTop={scrollTop}
        >
          <View className='stream-inner'>
            {messages.map((m, i) => (
              <ChatBubble key={i} role={m.kind} text={m.text} />
            ))}

            {/* 当前状态卡片。LLM 思考时先隐藏卡片,只显示 typing 指示器,避免双重 UI 干扰。 */}
            {!busy && state === 'PHOTO_UPLOAD' && <PhotoUpload onDone={onPhotoDone} />}

            {!busy && state === 'CONSULTATION' && uiPayload?.question && (
              <ConsultationForm
                turn={uiPayload as ConsultationTurn}
                onAnswer={onConsultationAnswer}
              />
            )}

            {!busy && state === 'SIZE_CONFIRM' && (
              <SizeInput
                initialWidth={uiPayload?.suggested_width_cm}
                initialHeight={uiPayload?.suggested_height_cm}
                onDone={onSizeDone}
              />
            )}

            {!busy && state === 'SASH_LAYOUT_RECOMMEND' && uiPayload?.options && (
              <SashLayoutCard options={uiPayload.options as SashLayoutOption[]} onSelect={onSashLayoutPicked} />
            )}

            {!busy && state === 'TYPE_RECOMMEND' && uiPayload?.options && (
              <WindowTypeCard
                options={uiPayload.options as WindowTypeOption[]}
                selectedSashLayout={uiPayload.selected_sash_layout as any}
                onSelect={onTypePicked}
              />
            )}

            {!busy && state === 'QUOTE' && uiPayload?.quote && (
              <>
                {uiPayload.render_image_url ? (
                  <View className='card'>
                    <Text className='card-title'>第 7 步 · 效果图</Text>
                    <Image src={uiPayload.render_image_url as string} mode='aspectFit' style={{ width: '100%', borderRadius: 16 }} />
                    <Text className='render-note'>效果图仅供参考,实际产品以现场为准</Text>
                  </View>
                ) : null}
                <QuoteCard quote={uiPayload.quote as Quote} onDecision={onQuoteDecision} />
              </>
            )}

            {!busy && state === 'PREFERENCE_CHAT' && uiPayload?.styles && (
              <StyleSelector
                styles={uiPayload.styles as StyleOption[]}
                frameColors={uiPayload.frame_colors as FrameColor[]}
                onDone={onStyleDone}
              />
            )}

            {!busy && state === 'RENDER' && uiPayload?.task_id && (
              <RenderResult taskId={uiPayload.task_id as string} onAction={onRenderAction} />
            )}

            {!busy && state === 'LEAD_CAPTURE' && <LeadForm onSubmit={onLeadSubmit} />}

            {!busy && state === 'END' && (
              <View className='card'>
                <Text className='card-title'>已完成</Text>
                <Text>感谢咨询。设计师会主动联系您。</Text>
              </View>
            )}

            {busy && <TypingIndicator />}
          </View>
        </ScrollView>
      )}
    </View>
  )
}

function formatConsultationAnswer(answer: string): string {
  return answer
}
