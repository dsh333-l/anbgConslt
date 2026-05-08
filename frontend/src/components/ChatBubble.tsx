/**
 * 对话气泡。
 * - assistant: 无气泡背景,纯文字 (Claude 风格), 顶部小字标 "睿铭顾问"
 * - user: 圆角米色框,靠右
 */
import { View, Text } from '@tarojs/components'
import './ChatBubble.css'

export interface ChatBubbleProps {
  role: 'assistant' | 'user'
  text: string
}

export default function ChatBubble({ role, text }: ChatBubbleProps) {
  if (role === 'user') {
    return (
      <View className='msg msg-user'>
        <View className='user-bubble'>
          <Text>{text}</Text>
        </View>
      </View>
    )
  }
  return (
    <View className='msg msg-assistant'>
      <Text className='speaker'>睿铭顾问</Text>
      <View className='assistant-text'>
        <Text>{text}</Text>
      </View>
    </View>
  )
}
