/** S7: 渲染结果 + 重渲/继续。真实渲染任务会轮询即梦任务状态。 */
import { useEffect, useState } from 'react'
import { View, Text, Image, Button } from '@tarojs/components'

import { api } from '../api/client'
import './Card.css'

interface Props {
  taskId: string
  onAction: (action: 're_render' | 'switch_style' | 'continue', imageUrl?: string | null) => void
}

export default function RenderResult({ taskId, onAction }: Props) {
  const [imageUrl, setImageUrl] = useState<string | null>(null)
  const [pending, setPending] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | null = null
    setPending(true)
    setImageUrl(null)
    setError(null)

    const poll = async () => {
      try {
        const r = await api.renderStatus(taskId)
        if (cancelled) return
        if (r.status === 'done' && r.image_url) {
          setImageUrl(r.image_url)
          setPending(false)
          return
        }
        if (r.status === 'failed') {
          setError(r.message || '渲染失败')
          setPending(false)
          return
        }
        timer = setTimeout(poll, 4000)
      } catch {
        if (!cancelled) {
          setError('查询渲染状态失败')
          setPending(false)
        }
      }
    }

    poll()
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [taskId])

  return (
    <View className='card'>
      <Text className='card-title'>第 7 步 · 效果图</Text>
      {pending && !imageUrl ? (
        <View className='render-loading'>
          <View className='upload-spinner render-spinner' />
          <View className='render-loading-copy'>
            <View>
              <Text className='render-loading-title'>正在生成效果图</Text>
              <Text className='render-loading-dots'>...</Text>
            </View>
            <Text className='render-loading-desc'>通常需要 20-60 秒,请稍等</Text>
          </View>
        </View>
      ) : imageUrl ? (
        <Image src={imageUrl} mode='aspectFit' style={{ width: '100%', borderRadius: 16 }} />
      ) : (
        <Text>{error || '渲染失败,可以重试一下。'}</Text>
      )}
      <Text className='render-note'>
        效果图仅供参考,实际产品以现场为准
      </Text>
      {!pending ? (
        <View className='btn-row'>
          <Button className='btn btn-primary' disabled={!imageUrl} onClick={() => onAction('continue', imageUrl)}>
            <Text className='btn-label btn-label-primary'>就这版,计算报价</Text>
          </Button>
          <Button className='btn btn-ghost' onClick={() => onAction('re_render', imageUrl)}>
            <Text className='btn-label btn-label-ghost'>不满意重新生成</Text>
          </Button>
          <Button className='btn btn-ghost' onClick={() => onAction('switch_style', imageUrl)}>
            <Text className='btn-label btn-label-ghost'>切换风格</Text>
          </Button>
        </View>
      ) : null}
    </View>
  )
}
