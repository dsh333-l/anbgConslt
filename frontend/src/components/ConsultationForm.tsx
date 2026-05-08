/** S2: 安贝格 SOP AI 咨询 agent 单轮自由问答。 */
import { useEffect, useState } from 'react'
import { View, Text, Button, Textarea } from '@tarojs/components'
import './Card.css'

export interface ConsultationQuestion {
  id: string
  title: string
  prompt?: string
  placeholder?: string
  hint?: string
  progress_label?: string
}

export interface ConsultationTurn {
  done: boolean
  question?: ConsultationQuestion | null
  progress?: { answered: number; required: number }
  analysis?: Record<string, unknown>
  mode?: 'free_text'
}

export type ConsultationAnswerPayload = {
  question_id: string
  answer: string
}

interface Props {
  turn: ConsultationTurn
  onAnswer: (payload: ConsultationAnswerPayload) => void | Promise<void>
}

export default function ConsultationForm({ turn, onAnswer }: Props) {
  const question = turn.question
  const [answer, setAnswer] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setAnswer('')
    setSubmitting(false)
  }, [question?.id])

  if (!question) return null

  const cleaned = answer.trim()
  const prompt = question.prompt || question.title
  const submit = async () => {
    if (!cleaned || submitting) return
    setSubmitting(true)
    try {
      await onAnswer({ question_id: question.id, answer: cleaned })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <View className='card'>
      <View className='consult-agent-head'>
        <Text className='card-title'>第 2 步 · AI 咨询分析</Text>
        {turn.progress ? (
          <Text className='consult-progress'>
            {turn.progress.answered + 1}/{turn.progress.required}
          </Text>
        ) : null}
      </View>
      <Text className='consult-intro'>我会按现场照片和您的回答逐步判断需求。</Text>
      <View className='consult-question'>
        <View className='consult-question-head'>
          <Text className='consult-question-title'>{question.title}</Text>
          {question.progress_label ? (
            <Text className='consult-question-type'>{question.progress_label}</Text>
          ) : null}
        </View>
        <Text className='consult-question-prompt'>{prompt}</Text>
        {question.hint ? <Text className='consult-hint'>{question.hint}</Text> : null}
        <Textarea
          className='consult-textarea'
          value={answer}
          maxlength={240}
          placeholder={question.placeholder || '直接输入您的情况'}
          onInput={(event) => setAnswer(event.detail.value)}
        />
      </View>
      <View className='btn-row'>
        <Button className='btn btn-primary' loading={submitting} disabled={!cleaned || submitting} onClick={submit}>
          发送
        </Button>
      </View>
    </View>
  )
}
