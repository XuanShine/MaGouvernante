/** Web NFC n'existe que dans Chrome sur Android. Ailleurs, le téléphone ouvre l'adresse de la pastille lui-même. */

interface LecteurNfc extends EventTarget {
  scan(options?: { signal?: AbortSignal }): Promise<void>
  write(message: { records: { recordType: 'url'; data: string }[] }, options?: { signal?: AbortSignal }): Promise<void>
  onreading: ((evenement: { message: { records: { recordType: string; data?: DataView }[] } }) => void) | null
}
declare global {
  interface Window {
    NDEFReader?: new () => LecteurNfc
  }
}

export const nfcDisponible = typeof window !== 'undefined' && 'NDEFReader' in window

export function jetonDansAdresse(adresse: string): string | null {
  return /\/t\/([\w-]+)\/?$/.exec(adresse.trim())?.[1] ?? null
}

/** Attend qu'on approche une pastille. */
export async function lirePastille(signal: AbortSignal): Promise<string> {
  const lecteur = new window.NDEFReader!()
  await lecteur.scan({ signal })
  return new Promise((resoudre, rejeter) => {
    signal.addEventListener('abort', () => rejeter(signal.reason))
    lecteur.onreading = ({ message }) => {
      for (const { recordType, data } of message.records) {
        const jeton = recordType === 'url' && data ? jetonDansAdresse(new TextDecoder().decode(data)) : null
        if (jeton) return resoudre(jeton)
      }
    }
  })
}

export async function ecrirePastille(adresse: string, signal: AbortSignal): Promise<void> {
  await new window.NDEFReader!().write({ records: [{ recordType: 'url', data: adresse }] }, { signal })
}
