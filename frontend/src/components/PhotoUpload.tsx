/** S1: 拍照/选图。H5 用 chooseImage 调起文件选择器,再用 uploadFile 传到后端。 */
import { useState } from 'react'
import { View, Text, Image, Button } from '@tarojs/components'
import Taro from '@tarojs/taro'

import { api, UploadImageResponse } from '../api/client'
import './Card.css'

interface Props {
  onDone: (resp: UploadImageResponse) => Promise<void> | void
}

type UploadStage = 'idle' | 'picking' | 'uploading' | 'recognizing' | 'advancing'

export default function PhotoUpload({ onDone }: Props) {
  const [preview, setPreview] = useState<string | null>(null)
  const [uploadStage, setUploadStage] = useState<UploadStage>('idle')
  const [error, setError] = useState<string | null>(null)

  const loading = uploadStage !== 'idle'
  const statusText = uploadStage === 'picking'
    ? '正在打开相册...'
    : uploadStage === 'advancing'
      ? '识别完成,正在进入 AI 咨询...'
      : uploadStage === 'recognizing'
        ? '图片已上传,正在真实识别窗洞...'
        : '图片正在上传...'

  const pickAndUpload = async () => {
    if (loading) return
    setUploadStage('picking')
    setError(null)
    try {
      const picked = await Taro.chooseImage({ count: 1, sizeType: ['compressed'] })
      const filePath = picked.tempFilePaths?.[0]
      if (!filePath) {
        Taro.showToast({ title: '未选择图片', icon: 'none' })
        return
      }
      setPreview(filePath)
      setUploadStage('uploading')
      const uploaded = await api.uploadImage(filePath)
      setUploadStage('recognizing')
      const resp = await waitForCv(uploaded)
      setUploadStage('advancing')
      await onDone(resp)
    } catch (err) {
      const message = String((err as { errMsg?: string })?.errMsg || err || '')
      if (!message.includes('cancel')) {
        setError(uploadErrorText(message))
        Taro.showToast({ title: '上传失败,请重试', icon: 'none' })
      }
    } finally {
      setUploadStage('idle')
    }
  }

  return (
    <View className='card'>
      <Text className='card-title'>第 1 步 · 拍一张洞口照片</Text>
      {preview ? (
        <View className='photo-preview-wrap'>
          <Image src={preview} mode='aspectFill' className='photo-preview' />
          {loading ? (
            <View className='photo-upload-overlay'>
              <View className='upload-spinner' />
              <Text className='photo-upload-overlay-text'>{statusText}</Text>
            </View>
          ) : null}
        </View>
      ) : loading ? (
        <View className='upload-status'>
          <View className='upload-spinner' />
          <Text>{statusText}</Text>
        </View>
      ) : null}
      {error ? <Text className='upload-error'>{error}</Text> : null}
      <Button className='btn btn-primary' loading={loading} disabled={loading} onClick={pickAndUpload}>
        {loading ? '处理中...' : preview ? '重新选择' : '选择/拍摄'}
      </Button>
    </View>
  )
}

function uploadErrorText(message: string): string {
  if (message.includes('session')) return '会话已失效,请刷新后重新开始。'
  if (message.includes('invalid_upload_response')) return '图片已上传,但前端没有读到识别结果,请重试。'
  if (message.includes('vision_analysis_failed')) return '图片已上传,但视觉识别失败,请重新选择或稍后重试。'
  if (message.includes('vision_analysis_timeout')) return '图片已上传,但识别时间太久,请稍后重试。'
  if (message.includes('chat_message_failed')) return '图片已识别,但没有进入下一步咨询,请重试。'
  return '上传或识别没有完成,请重新选择图片。'
}

async function waitForCv(uploaded: UploadImageResponse): Promise<UploadImageResponse> {
  if (uploaded.cv_result) return uploaded
  if (!uploaded.cv_task_id) throw new Error('invalid_upload_response')

  const deadline = Date.now() + 120000
  while (Date.now() < deadline) {
    const status = await api.uploadStatus(uploaded.cv_task_id)
    if (status.status === 'done' && status.cv_result) {
      return { ...uploaded, cv_status: 'done', cv_result: status.cv_result }
    }
    if (status.status === 'failed') {
      throw new Error(status.message || 'vision_analysis_failed')
    }
    await sleep(1800)
  }
  throw new Error('vision_analysis_timeout')
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}
