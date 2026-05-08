/** S4: 按洞口尺寸推荐窗扇分格。 */
import { useState } from 'react'
import { View, Text, Button } from '@tarojs/components'
import './Card.css'

export interface SashLayoutOption {
  id: string
  name: string
  pattern: string
  ratio: string
  reason: string
  best_for?: string[]
  opening_hint?: string
  tag?: string
}

interface Props {
  options: SashLayoutOption[]
  onSelect: (layoutId: string) => void
}

export default function SashLayoutCard({ options, onSelect }: Props) {
  const [picked, setPicked] = useState<string | null>(options[0]?.id || null)

  return (
    <View className='card'>
      <Text className='card-title'>第 4 步 · 推荐窗扇分格</Text>
      <Text className='consult-intro'>先定分格比例,再选开启方式,效果图和报价会更接近真实落地方案。</Text>
      <View style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        {options.map((opt) => (
          <View
            key={opt.id}
            className={`option ${picked === opt.id ? 'option-selected' : ''}`}
            onClick={() => setPicked(opt.id)}
          >
            <View className='option-head'>
              <Text className='option-name'>{opt.name}</Text>
              {opt.tag ? <Text className='option-tag'>{opt.tag}</Text> : null}
            </View>
            <View className='option-desc'>
              <Text>{opt.pattern} · {opt.ratio}</Text>
            </View>
            <Text className='option-body'>{opt.reason}</Text>
            {opt.opening_hint ? <Text className='option-desc'>{opt.opening_hint}</Text> : null}
          </View>
        ))}
      </View>
      <View className='btn-row'>
        <Button
          className='btn btn-primary'
          disabled={!picked}
          onClick={() => picked && onSelect(picked)}
        >
          下一步选开启方式
        </Button>
      </View>
    </View>
  )
}
