/** S5: 根据分格选择开启方式。 */
import { useState } from 'react'
import { View, Text, Button } from '@tarojs/components'
import './Card.css'

export interface WindowTypeOption {
  id: string
  name: string
  operation?: string
  description?: string
  product_type_id?: string
  product_type_name?: string
  pros?: string[]
  tradeoffs?: string[]
  best_for?: string[]
  scenes?: string[]
  specs?: { glass?: string; frame?: string; hardware?: string }
  tag?: string
}

interface Props {
  options: WindowTypeOption[]
  selectedSashLayout?: { name?: string; pattern?: string; ratio?: string } | null
  onSelect: (typeId: string) => void
}

export default function WindowTypeCard({ options, selectedSashLayout, onSelect }: Props) {
  const [picked, setPicked] = useState<string | null>(null)

  return (
    <View className='card'>
      <Text className='card-title'>第 5 步 · 选择开启方式</Text>
      {selectedSashLayout?.name ? (
        <Text className='consult-intro'>
          已选分格: {selectedSashLayout.name}{selectedSashLayout.ratio ? ` · ${selectedSashLayout.ratio}` : ''}
        </Text>
      ) : null}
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
              <Text>{openingMeta(opt)}</Text>
            </View>
            {opt.description ? <Text className='option-body'>{opt.description}</Text> : null}
            {opt.pros?.length ? (
              <Text className='option-desc'>优点: {opt.pros.join(' / ')}</Text>
            ) : null}
            {opt.tradeoffs?.length ? (
              <Text className='option-desc'>取舍: {opt.tradeoffs.join(' / ')}</Text>
            ) : null}
          </View>
        ))}
      </View>
      <View className='btn-row'>
        <Button
          className='btn btn-primary'
          disabled={!picked}
          onClick={() => picked && onSelect(picked)}
        >
          下一步选效果图风格
        </Button>
      </View>
    </View>
  )
}

function openingMeta(opt: WindowTypeOption): string {
  if (opt.operation || opt.product_type_name) {
    return [opt.operation, opt.product_type_name].filter(Boolean).join(' · ')
  }
  const scenes = opt.scenes?.join(' / ')
  const specs = opt.specs ? [opt.specs.glass, opt.specs.frame, opt.specs.hardware].filter(Boolean).join(' · ') : ''
  return [scenes, specs].filter(Boolean).join(' · ')
}
