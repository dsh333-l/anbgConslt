/** S6: 效果图目标风格 + 窗框色偏好。 */
import { useState } from 'react'
import { View, Text, Image, Button } from '@tarojs/components'
import './Card.css'

export interface StyleOption {
  id: string
  name: string
  image: string
  group?: 'home' | 'easter_egg'
  description?: string
}
export interface FrameColor { id: string; name: string; swatch: string }

interface Props {
  styles: StyleOption[]
  frameColors: FrameColor[]
  onDone: (sel: { decoration_style: string; frame_color_pref: string | null }) => void
}

export default function StyleSelector({ styles, frameColors, onDone }: Props) {
  const [pickStyle, setPickStyle] = useState<string | null>(null)
  const [pickFrame, setPickFrame] = useState<string | null>(null)
  const homeStyles = styles.filter((s) => s.group !== 'easter_egg')
  const easterEggStyles = styles.filter((s) => s.group === 'easter_egg')

  const submit = () => {
    if (!pickStyle) return
    const styleName = styles.find((s) => s.id === pickStyle)?.name || pickStyle
    const frameName = pickFrame ? frameColors.find((f) => f.id === pickFrame)?.name || null : null
    onDone({ decoration_style: styleName, frame_color_pref: frameName })
  }

  return (
    <View className='card'>
      <Text className='card-title'>第 6 步 · 想要什么效果图风格</Text>
      <StyleGrid styles={homeStyles} picked={pickStyle} onPick={setPickStyle} />

      {easterEggStyles.length ? (
        <>
          <Text className='card-title' style={{ marginTop: 28 }}>彩蛋模式</Text>
          <StyleGrid styles={easterEggStyles} picked={pickStyle} onPick={setPickStyle} />
        </>
      ) : null}

      <Text className='card-title' style={{ marginTop: 28 }}>窗框颜色 (可选)</Text>
      <View className='swatch-row'>
        {frameColors.map((f) => (
          <View
            key={f.id}
            className={`swatch ${pickFrame === f.id ? 'swatch-selected' : ''}`}
            onClick={() => setPickFrame(f.id)}
          >
            <View className='swatch-dot' style={{ background: f.swatch }} />
            <Text>{f.name}</Text>
          </View>
        ))}
      </View>

      <View className='btn-row'>
        <Button className='btn btn-primary' disabled={!pickStyle} onClick={submit}>
          开始渲染
        </Button>
      </View>
    </View>
  )
}

function StyleGrid({
  styles,
  picked,
  onPick,
}: {
  styles: StyleOption[]
  picked: string | null
  onPick: (id: string) => void
}) {
  return (
    <View className='style-grid'>
      {styles.map((s) => (
        <View
          key={s.id}
          className={`style-tile ${picked === s.id ? 'style-tile-selected' : ''}`}
          onClick={() => onPick(s.id)}
        >
          <Image className='style-tile-img' src={s.image} mode='aspectFill' />
          <View className='style-tile-copy'>
            <Text className='style-tile-name'>{s.name}</Text>
            {s.description ? <Text className='style-tile-desc'>{s.description}</Text> : null}
          </View>
        </View>
      ))}
    </View>
  )
}
