const COTE_MAX = 1600

/** Réduit une photo avant de la garder : moins de place sur le téléphone, envoi rapide en Wi-Fi faible. */
export async function reduirePhoto(fichier: File): Promise<Blob> {
  const image = await createImageBitmap(fichier, { imageOrientation: 'from-image' })
  const echelle = Math.min(1, COTE_MAX / Math.max(image.width, image.height))
  const toile = document.createElement('canvas')
  toile.width = Math.round(image.width * echelle)
  toile.height = Math.round(image.height * echelle)
  toile.getContext('2d')!.drawImage(image, 0, 0, toile.width, toile.height)
  image.close()
  return new Promise((resoudre, rejeter) =>
    toile.toBlob((blob) => (blob ? resoudre(blob) : rejeter(new Error('Photo illisible'))), 'image/jpeg', 0.82),
  )
}
