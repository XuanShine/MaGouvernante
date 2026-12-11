export interface SseEvent {
  type: string
  hotel_id?: number
  chambre_id?: number
  date?: string
  [key: string]: unknown
}

export class SseClient {
  private source: EventSource | null = null

  connect(onEvent: (evt: SseEvent) => void) {
    this.disconnect()
    this.source = new EventSource('/api/events/stream', { withCredentials: true })
    this.source.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(msg.data) as SseEvent
        onEvent(parsed)
      } catch {
        // ignore keepalive or malformed payload
      }
    }
  }

  disconnect() {
    if (this.source) {
      this.source.close()
      this.source = null
    }
  }
}
