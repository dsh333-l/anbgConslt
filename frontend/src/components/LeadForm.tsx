/** S8: 留联系方式。 */
import { useState } from 'react'
import { View, Text, Input, Button } from '@tarojs/components'
import './Card.css'

interface Props {
  onSubmit: (info: { phone?: string; wechat?: string }) => void
}

export default function LeadForm({ onSubmit }: Props) {
  const [phone, setPhone] = useState('')
  const [wechat, setWechat] = useState('')

  const submit = () => {
    if (!phone && !wechat) return
    onSubmit({ phone: phone || undefined, wechat: wechat || undefined })
  }

  return (
    <View className='card'>
      <Text className='card-title'>第 8 步 · 留个联系方式</Text>
      <View className='field'>
        <Text>手机号</Text>
        <Input
          className='input'
          type='tel'
          placeholder='设计师24小时内联系'
          value={phone}
          onInput={(e) => setPhone(e.detail.value)}
        />
      </View>
      <View className='field'>
        <Text>微信号 (二选一)</Text>
        <Input
          className='input'
          placeholder='不便接电话留微信也行'
          value={wechat}
          onInput={(e) => setWechat(e.detail.value)}
        />
      </View>
      <View className='btn-row'>
        <Button className='btn btn-primary' disabled={!phone && !wechat} onClick={submit}>
          提交
        </Button>
      </View>
    </View>
  )
}
