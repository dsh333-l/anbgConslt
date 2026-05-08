/** 顾问"打字中"提示。LLM 响应较慢 (K2.6 推理模式 15-30s),需要明确视觉反馈。 */
import { View, Text } from '@tarojs/components'
import './TypingIndicator.css'

export default function TypingIndicator() {
  return (
    <View className='typing'>
      <Text className='typing-label'>睿铭顾问</Text>
      <View className='typing-dots'>
        <View className='dot' />
        <View className='dot' />
        <View className='dot' />
      </View>
    </View>
  )
}
