import { useState, useEffect, useRef, useCallback } from 'react'
import { createChart, ColorType, CrosshairMode } from 'lightweight-charts'

// ─────────────────────────────────────────────────────────────────────────────
// Navigator canvas — draws a mini area chart with a draggable window overlay
// ─────────────────────────────────────────────────────────────────────────────
function NavigatorBar({ overviewData, onWindowChange }) {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  // Window stored as [leftIdx, rightIdx] into overviewData
  const windowRef = useRef({ left: 0, right: 1 })
  const dragRef = useRef({ active: false, mode: null, startX: 0, startLeft: 0, startRight: 0 })
  const [windowState, setWindowState] = useState({ left: 0, right: 1 })

  // Initialize window to show the last ~252 bars (1Y default)
  useEffect(() => {
    if (!overviewData || overviewData.length === 0) return
    const total = overviewData.length
    const defaultDays = Math.min(252, total)
    const left = Math.max(0, (total - defaultDays) / total)
    const right = 1.0
    windowRef.current = { left, right }
    setWindowState({ left, right })
  }, [overviewData])

  const draw = useCallback(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container || !overviewData || overviewData.length === 0) return

    const dpr = window.devicePixelRatio || 1
    const w = container.clientWidth
    const h = 68
    canvas.width = w * dpr
    canvas.height = h * dpr
    canvas.style.width = `${w}px`
    canvas.style.height = `${h}px`
    const ctx = canvas.getContext('2d')
    ctx.scale(dpr, dpr)

    // Background
    ctx.fillStyle = '#f8fafc'
    ctx.fillRect(0, 0, w, h)

    // Price line
    const prices = overviewData.map(d => d.close)
    const minP = Math.min(...prices)
    const maxP = Math.max(...prices)
    const priceRange = maxP - minP || 1
    const pad = 6

    const px = (i) => (i / (overviewData.length - 1)) * w
    const py = (p) => h - pad - ((p - minP) / priceRange) * (h - pad * 2)

    // Fill area
    ctx.beginPath()
    ctx.moveTo(px(0), py(prices[0]))
    prices.forEach((p, i) => ctx.lineTo(px(i), py(p)))
    ctx.lineTo(px(prices.length - 1), h)
    ctx.lineTo(0, h)
    ctx.closePath()
    ctx.fillStyle = '#dbeafe'
    ctx.fill()

    // Line
    ctx.beginPath()
    prices.forEach((p, i) => {
      if (i === 0) ctx.moveTo(px(i), py(p))
      else ctx.lineTo(px(i), py(p))
    })
    ctx.strokeStyle = '#3b82f6'
    ctx.lineWidth = 1.5
    ctx.stroke()

    // Dim areas outside window
    const { left, right } = windowRef.current
    const winX = left * w
    const winW = (right - left) * w

    ctx.fillStyle = 'rgba(0,0,0,0.28)'
    ctx.fillRect(0, 0, winX, h)
    ctx.fillRect(winX + winW, 0, w - winX - winW, h)

    // Window border
    ctx.strokeStyle = '#1a56db'
    ctx.lineWidth = 2
    ctx.strokeRect(winX + 1, 1, winW - 2, h - 2)

    // Resize handles
    ctx.fillStyle = '#1a56db'
    ctx.fillRect(winX - 3, 0, 6, h)
    ctx.fillRect(winX + winW - 3, 0, 6, h)
  }, [overviewData])

  // Redraw whenever window changes
  useEffect(() => { draw() }, [windowState, draw])
  useEffect(() => {
    window.addEventListener('resize', draw)
    return () => window.removeEventListener('resize', draw)
  }, [draw])

  const getMode = (x) => {
    const w = canvasRef.current?.clientWidth || 1
    const { left, right } = windowRef.current
    const lx = left * w, rx = right * w
    const zone = 8
    if (Math.abs(x - lx) <= zone) return 'resize-left'
    if (Math.abs(x - rx) <= zone) return 'resize-right'
    if (x > lx && x < rx) return 'move'
    return 'jump'
  }

  const getCursor = (x) => {
    const m = getMode(x)
    return m === 'move' ? 'grab' : m === 'jump' ? 'crosshair' : 'ew-resize'
  }

  const onMouseDown = (e) => {
    const x = e.nativeEvent.offsetX
    const mode = getMode(x)
    const { left, right } = windowRef.current

    if (mode === 'jump') {
      // Click outside window — center window on click point
      const w = canvasRef.current.clientWidth
      const pct = x / w
      const half = (right - left) / 2
      const newLeft = Math.max(0, Math.min(1 - (right - left), pct - half))
      const newRight = newLeft + (right - left)
      windowRef.current = { left: newLeft, right: newRight }
      setWindowState({ left: newLeft, right: newRight })
      onWindowChange?.(newLeft, newRight)
      return
    }

    dragRef.current = { active: true, mode, startX: x, startLeft: left, startRight: right }
    canvasRef.current.style.cursor = mode === 'move' ? 'grabbing' : 'ew-resize'
  }

  const onMouseMove = (e) => {
    const x = e.nativeEvent.offsetX
    canvasRef.current.style.cursor = getCursor(x)
    if (!dragRef.current.active) return

    const cw = canvasRef.current.clientWidth
    const dx = (x - dragRef.current.startX) / cw
    const { mode, startLeft, startRight } = dragRef.current
    const winW = startRight - startLeft
    let newLeft = startLeft, newRight = startRight

    if (mode === 'move') {
      newLeft = Math.max(0, Math.min(1 - winW, startLeft + dx))
      newRight = newLeft + winW
    } else if (mode === 'resize-left') {
      newLeft = Math.max(0, Math.min(startRight - 0.02, startLeft + dx))
    } else if (mode === 'resize-right') {
      newRight = Math.max(startLeft + 0.02, Math.min(1, startRight + dx))
    }

    windowRef.current = { left: newLeft, right: newRight }
    setWindowState({ left: newLeft, right: newRight })
    onWindowChange?.(newLeft, newRight)
  }

  const onMouseUp = () => {
    dragRef.current.active = false
    canvasRef.current.style.cursor = 'default'
  }

  return (
    <div ref={containerRef} className="w-full select-none">
      <canvas
        ref={canvasRef}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
        onMouseLeave={onMouseUp}
        className="block w-full rounded-b-lg"
        style={{ cursor: 'default' }}
      />
    </div>
  )
}


// ─────────────────────────────────────────────────────────────────────────────
// Main Chart
// ─────────────────────────────────────────────────────────────────────────────
export default function Chart({ data, overviewData, timeFormat = 'date', onNavigatorChange }) {
  const containerRef = useRef(null)
  const chartRef = useRef(null)
  const seriesRef = useRef(null)

  useEffect(() => {
    if (!containerRef.current) return

    const isIntraday = timeFormat === 'timestamp'
    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: '#ffffff' },
        textColor: '#6b7280',
        fontFamily: 'Inter, system-ui, sans-serif',
        fontSize: 12,
      },
      width: containerRef.current.clientWidth,
      height: 360,
      grid: {
        vertLines: { color: '#f3f4f6' },
        horzLines: { color: '#f3f4f6' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: '#1a56db', width: 1, style: 3 },
        horzLine: { color: '#1a56db', width: 1, style: 3 },
      },
      rightPriceScale: {
        borderColor: '#e5e7eb',
        scaleMargins: { top: 0.08, bottom: 0.08 },
      },
      timeScale: {
        borderColor: '#e5e7eb',
        timeVisible: isIntraday,
        secondsVisible: false,
        fixLeftEdge: true,
        fixRightEdge: true,
      },
      handleScale: {
        mouseWheel: true,
        pinch: true,
        axisPressedMouseMove: true,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
    })

    chartRef.current = chart

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#10b981',
      downColor: '#ef4444',
      borderUpColor: '#10b981',
      borderDownColor: '#ef4444',
      wickUpColor: '#10b981',
      wickDownColor: '#ef4444',
    })
    seriesRef.current = candleSeries

    if (data && data.length > 0) {
      candleSeries.setData(data)
      chart.timeScale().fitContent()
    }

    const handleResize = () => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth })
      }
    }
    window.addEventListener('resize', handleResize)
    return () => { window.removeEventListener('resize', handleResize); chart.remove() }
  }, [timeFormat])

  useEffect(() => {
    if (seriesRef.current && data && data.length > 0) {
      seriesRef.current.setData(data)
      chartRef.current?.timeScale().fitContent()
    }
  }, [data])

  const showNavigator = overviewData && overviewData.length > 0 && timeFormat === 'date'

  // When navigator window changes, update main chart's visible range
  const handleNavigatorChange = (leftPct, rightPct) => {
    if (!chartRef.current || !data || data.length === 0) return
    const total = data.length
    chartRef.current.timeScale().setVisibleLogicalRange({
      from: leftPct * total,
      to: rightPct * total,
    })
    onNavigatorChange?.(leftPct, rightPct)
  }

  return (
    <div>
      <div
        ref={containerRef}
        className={`w-full overflow-hidden ${showNavigator ? 'rounded-t-lg' : 'rounded-lg'}`}
      />
      {showNavigator && (
        <NavigatorBar
          overviewData={overviewData}
          onWindowChange={handleNavigatorChange}
        />
      )}
    </div>
  )
}
