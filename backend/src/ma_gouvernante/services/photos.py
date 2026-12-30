from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError

from ma_gouvernante.config import lire_reglages
from ma_gouvernante.erreurs import CodeErreur, Erreur, introuvable

TAILLE_MAX = 10 * 1024 * 1024
COTE_MAX = 1600


def enregistrer(hotel_id: int, contenu: bytes) -> str:
    """Convertit en WebP réduit, sans métadonnées (position GPS comprise). Renvoie le chemin relatif."""
    if len(contenu) > TAILLE_MAX:
        raise Erreur(CodeErreur.photo_trop_lourde, "La photo dépasse 10 Mo")
    sortie = BytesIO()
    try:
        with Image.open(BytesIO(contenu)) as source:
            image = ImageOps.exif_transpose(source)
            if image.has_transparency_data:
                image = image.convert("RGBA")
                fond = Image.new("RGBA", image.size, "white")
                image = Image.alpha_composite(fond, image)
            image = image.convert("RGB")
            image.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
            image.save(sortie, format="WEBP", quality=82, method=4)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as erreur:
        raise Erreur(CodeErreur.photo_invalide, "Ce fichier n'est pas une image lisible") from erreur

    relatif = Path(f"hotel_{hotel_id}") / f"{uuid4().hex}.webp"
    cible = lire_reglages().MEDIA_DIR / relatif
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_bytes(sortie.getvalue())
    return relatif.as_posix()


def effacer(relatif: str) -> None:
    (lire_reglages().MEDIA_DIR / relatif).unlink(missing_ok=True)


def localiser(relatif: str) -> Path:
    racine = lire_reglages().MEDIA_DIR.resolve()
    chemin = (racine / relatif).resolve()
    if not chemin.is_relative_to(racine) or not chemin.is_file():
        raise introuvable("Photo")
    return chemin
