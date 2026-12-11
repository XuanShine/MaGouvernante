export function isWebNfcSupported(): boolean {
  return typeof window !== 'undefined' && 'NDEFReader' in window && typeof window.NDEFReader === 'function'
}

export function extractNfcToken(raw: string): string | null {
  const trimmed = raw.trim()
  if (!trimmed) return null
  const match = trimmed.match(/\/t\/([A-Za-z0-9_-]+)/)
  if (match?.[1]) {
    return match[1]
  }
  if (/^[A-Za-z0-9_-]{6,32}$/.test(trimmed)) {
    return trimmed
  }
  return null
}

function decodeRecordText(record: NDEFRecordData): string | null {
  if (!record.data) return null
  const decoder = new TextDecoder(record.encoding || 'utf-8')
  if (record.recordType === 'url') {
    return decoder.decode(record.data)
  }
  if (record.recordType === 'text') {
    return decoder.decode(record.data)
  }
  return null
}

export async function startNfcScan(
  onToken: (token: string, serialNumber: string) => void,
  onError: (message: string) => void,
): Promise<() => void> {
  if (!isWebNfcSupported() || !window.NDEFReader) {
    onError("Web NFC n'est disponible que sur Chrome/Edge Android en HTTPS.")
    return () => {}
  }

  const controller = new AbortController()
  const ndef = new window.NDEFReader()

  ndef.onreadingerror = () => {
    onError('Tag détecté mais illisible. Approchez de nouveau la pastille.')
  }

  ndef.onreading = (event) => {
    for (const record of event.message.records) {
      const value = decodeRecordText(record)
      if (!value) continue
      const token = extractNfcToken(value)
      if (token) {
        if ('vibrate' in navigator) {
          navigator.vibrate(60)
        }
        onToken(token, event.serialNumber || '')
        return
      }
    }
    onError('Cette pastille NFC ne contient pas de lien MaGouvernante valide.')
  }

  try {
    await ndef.scan({ signal: controller.signal })
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'Impossible de démarrer le lecteur NFC.'
    onError(msg)
  }

  return () => controller.abort()
}

export async function writeNfcUrl(url: string, timeoutMs = 20000): Promise<void> {
  if (!isWebNfcSupported() || !window.NDEFReader) {
    throw new Error("L'écriture Web NFC nécessite Chrome/Edge sur Android en HTTPS.")
  }

  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  const ndef = new window.NDEFReader()

  try {
    await ndef.write(
      {
        records: [{ recordType: 'url', data: url }],
      },
      { overwrite: true, signal: controller.signal },
    )
    if ('vibrate' in navigator) {
      navigator.vibrate([50, 40, 80])
    }
  } finally {
    window.clearTimeout(timer)
  }
}
