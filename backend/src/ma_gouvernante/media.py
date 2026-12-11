from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_DIMENSION_PX = 1600
WEBP_QUALITY = 82


async def sauvegarder_photo_incident(
    hotel_id: int,
    incident_id: int,
    upload_file: UploadFile,
    media_dir: Path,
) -> tuple[str, int]:
    contenu = await upload_file.read(MAX_UPLOAD_BYTES + 1)
    if len(contenu) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="La photo dépasse la taille maximale de 10 Mo",
        )
    if not contenu:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fichier photo vide")

    try:
        with Image.open(BytesIO(contenu)) as img_raw:
            img = ImageOps.exif_transpose(img_raw)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            elif img.mode == "RGBA":
                fond = Image.new("RGB", img.size, (255, 255, 255))
                fond.paste(img, mask=img.split()[3])
                img = fond
            img.thumbnail((MAX_DIMENSION_PX, MAX_DIMENSION_PX), Image.Resampling.LANCZOS)

            buf = BytesIO()
            img.save(buf, format="WEBP", quality=WEBP_QUALITY, method=4)
            webp_bytes = buf.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format d'image non reconnu ou corrompu",
        ) from exc

    dossier_relatif = Path(f"hotel_{hotel_id}")
    nom_fichier = f"inc_{incident_id}_{uuid4().hex[:12]}.webp"
    chemin_relatif = dossier_relatif / nom_fichier

    cible = media_dir / chemin_relatif
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_bytes(webp_bytes)

    return chemin_relatif.as_posix(), len(webp_bytes)
