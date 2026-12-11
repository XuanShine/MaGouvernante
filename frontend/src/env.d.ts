/// <reference types="vite/client" />
/// <reference types="vite-plugin-pwa/client" />

interface NDEFRecordData {
  recordType: string
  mediaType?: string
  id?: string
  data?: DataView
  encoding?: string
  lang?: string
}

interface NDEFMessageData {
  records: NDEFRecordData[]
}

interface NDEFReadingEvent extends Event {
  serialNumber: string
  message: NDEFMessageData
}

interface NDEFWriteOptions {
  overwrite?: boolean
  signal?: AbortSignal
}

interface NDEFScanOptions {
  signal?: AbortSignal
}

declare class NDEFReader extends EventTarget {
  onreading: ((event: NDEFReadingEvent) => void) | null
  onreadingerror: ((event: Event) => void) | null
  scan(options?: NDEFScanOptions): Promise<void>
  write(
    message: string | { records: Array<{ recordType: string; data: string }> },
    options?: NDEFWriteOptions,
  ): Promise<void>
}

interface Window {
  NDEFReader?: typeof NDEFReader
}
