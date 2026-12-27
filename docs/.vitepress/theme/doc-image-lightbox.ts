export const MIN_ZOOM = 0.5
export const MAX_ZOOM = 3
export const ZOOM_STEP = 0.25
export const DOUBLE_CLICK_ZOOM = 1.75
export const MIN_ZOOMABLE_WIDTH = 64
export const MIN_ZOOMABLE_HEIGHT = 40

export type ZoomableImageDescriptor = {
  insideLink: boolean
  hasNoZoom: boolean
  src: string
  width: number
  height: number
}

export type LightboxLabels = {
  clickHint: string
  dialogLabel: string
  zoomOut: string
  zoomIn: string
  resetZoom: string
  openOriginal: string
  close: string
  shortcutHint: string
}

export function clampScale(scale: number): number {
  if (!Number.isFinite(scale)) return 1
  const clamped = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, scale))
  return Math.round(clamped * 100) / 100
}

export function stepScale(current: number, direction: 'in' | 'out'): number {
  const delta = direction === 'in' ? ZOOM_STEP : -ZOOM_STEP
  return clampScale(current + delta)
}

export function toggleZoomScale(current: number): number {
  return Math.abs(current - 1) < 0.05 ? DOUBLE_CLICK_ZOOM : 1
}

export function isZoomableImageDescriptor(info: ZoomableImageDescriptor): boolean {
  if (!info.src.trim()) return false
  if (info.insideLink || info.hasNoZoom) return false
  if (info.width < MIN_ZOOMABLE_WIDTH || info.height < MIN_ZOOMABLE_HEIGHT) return false
  return true
}

export function lightboxLabels(lang: string): LightboxLabels {
  if (lang.toLowerCase().startsWith('zh')) {
    return {
      clickHint: '點選檢視大圖',
      dialogLabel: '圖片大圖預覽',
      zoomOut: '縮小',
      zoomIn: '放大',
      resetZoom: '重置縮放',
      openOriginal: '在新標籤頁開啟原圖',
      close: '關閉 (Esc)',
      shortcutHint: '滾輪或雙擊縮放 · 放大後可拖動 · Esc 關閉'
    }
  }
  return {
    clickHint: 'Click to view full size',
    dialogLabel: 'Full-size image preview',
    zoomOut: 'Zoom out',
    zoomIn: 'Zoom in',
    resetZoom: 'Reset zoom',
    openOriginal: 'Open original in new tab',
    close: 'Close (Esc)',
    shortcutHint: 'Scroll or double-click to zoom · Drag to pan · Esc to close'
  }
}
