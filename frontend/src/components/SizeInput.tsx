/** S3: 确认/输入洞口尺寸 (cm)。 */
import { useState } from 'react'
import { View, Text, Input, Button } from '@tarojs/components'
import './Card.css'

interface Props {
  initialWidth?: number | null
  initialHeight?: number | null
  onDone: (size: { width_cm: number; height_cm: number }) => Promise<void> | void
}

export default function SizeInput({ initialWidth, initialHeight, onDone }: Props) {
  const [w, setW] = useState(initialWidth ? String(initialWidth) : '')
  const [h, setH] = useState(initialHeight ? String(initialHeight) : '')
  const [submitting, setSubmitting] = useState(false)

  const submit = async () => {
    if (submitting) return
    const width = parseInt(w, 10)
    const height = parseInt(h, 10)
    if (!width || !height) return
    setSubmitting(true)
    try {
      await onDone({ width_cm: width, height_cm: height })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <View className='card'>
      <Text className='card-title'>第 3 步 · 确认尺寸</Text>
      <View className='field'>
        <Text>宽度 (cm)</Text>
        <Input className='input' type='number' placeholder='请输入实际宽度' value={w} onInput={(e) => setW(e.detail.value)} />
      </View>
      <View className='field'>
        <Text>高度 (cm)</Text>
        <Input className='input' type='number' placeholder='请输入实际高度' value={h} onInput={(e) => setH(e.detail.value)} />
      </View>
      <View className='btn-row'>
        <Button className='btn btn-primary' loading={submitting} disabled={submitting} onClick={submit}>
          {submitting ? '确认中...' : '确认'}
        </Button>
      </View>
    </View>
  )
}
