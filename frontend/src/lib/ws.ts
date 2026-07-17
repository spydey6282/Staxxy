/** WebSocket client — auto-reconnecting, event-bus style. */

type Handler = (data: any) => void

class StaxxyWS {
  private ws: WebSocket | null = null
  private handlers = new Map<string, Set<Handler>>()
  private queue: string[] = []
  private retry = 0

  connect() {
    if (this.ws && this.ws.readyState <= WebSocket.OPEN) return
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    this.ws = new WebSocket(`${proto}://${location.host}/ws`)
    this.ws.onopen = () => {
      this.retry = 0
      this.queue.splice(0).forEach((m) => this.ws?.send(m))
      this.emit('_connected', null)
    }
    this.ws.onmessage = (ev) => {
      try {
        const { event, data } = JSON.parse(ev.data)
        this.emit(event, data)
      } catch {
        /* ignore malformed frames */
      }
    }
    this.ws.onclose = () => {
      this.emit('_disconnected', null)
      const delay = Math.min(500 * 2 ** this.retry++, 8000)
      setTimeout(() => this.connect(), delay)
    }
  }

  send(payload: object) {
    const msg = JSON.stringify(payload)
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(msg)
    else this.queue.push(msg)
  }

  on(event: string, handler: Handler): () => void {
    if (!this.handlers.has(event)) this.handlers.set(event, new Set())
    this.handlers.get(event)!.add(handler)
    return () => this.handlers.get(event)?.delete(handler)
  }

  private emit(event: string, data: any) {
    this.handlers.get(event)?.forEach((h) => h(data))
  }
}

export const staxxyWS = new StaxxyWS()
