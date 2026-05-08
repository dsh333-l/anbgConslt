/** 最后报价卡片 + 异议处理选项。 */
import { View, Text, Button } from '@tarojs/components'
import './Card.css'

export interface Quote {
  type_id: string
  type_name: string
  opening_mode?: string
  sash_layout?: string
  price: number
  min_total: number
  breakdown: { area_sqm: number; base_per_sqm: number; computed: number }
  valid_until: string
}

interface Props {
  quote: Quote
  onDecision: (d: 'accept' | 'reconsider') => void
}

export default function QuoteCard({ quote, onDecision }: Props) {
  return (
    <View className='card'>
      <Text className='card-title'>第 8 步 · 报价</Text>
      <View style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        <Text style={{ fontSize: '32px', fontWeight: 600 }}>{quote.type_name}</Text>
        {quote.sash_layout || quote.opening_mode ? (
          <Text style={{ fontSize: '23px', color: 'var(--text-muted)' }}>
            {[quote.sash_layout, quote.opening_mode].filter(Boolean).join(' · ')}
          </Text>
        ) : null}
        <Text className='serif' style={{ fontSize: '64px', color: 'var(--accent)' }}>
          ¥{Math.round(quote.price)}
        </Text>
        <Text style={{ fontSize: '22px', color: 'var(--text-muted)' }}>
          面积 {quote.breakdown.area_sqm.toFixed(2)} ㎡ · 单价 ¥{quote.breakdown.base_per_sqm}/㎡
        </Text>
        <Text style={{ fontSize: '22px', color: 'var(--text-faint)' }}>
          {quote.valid_until}
        </Text>
      </View>
      <View className='btn-row'>
        <Button className='btn btn-primary' onClick={() => onDecision('accept')}>
          可以,安排量尺
        </Button>
        <Button className='btn btn-ghost' onClick={() => onDecision('reconsider')}>
          换一款看看
        </Button>
      </View>
    </View>
  )
}
