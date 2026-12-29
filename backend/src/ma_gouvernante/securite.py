import hashlib
import secrets
import threading
import time
from collections import defaultdict

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

PREFIXE_CLE_API = "mg_"

_argon2 = PasswordHasher()
_HASH_FACTICE = _argon2.hash(secrets.token_urlsafe(16))


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return _argon2.hash(mot_de_passe)


def verifier_mot_de_passe(mot_de_passe: str, hash_connu: str | None) -> bool:
    """Prend le même temps que le compte existe ou non, pour ne pas révéler les identifiants."""
    try:
        return _argon2.verify(hash_connu or _HASH_FACTICE, mot_de_passe) and hash_connu is not None
    except (VerificationError, InvalidHashError):
        return False


def nouveau_jeton_session() -> str:
    return secrets.token_urlsafe(32)


def nouvelle_cle_api() -> str:
    return PREFIXE_CLE_API + secrets.token_urlsafe(32)


def nouveau_jeton_pastille() -> str:
    # Court : il tient dans la plus petite puce (NTAG213, 144 octets) avec une longue adresse.
    return secrets.token_urlsafe(9)


def empreinte(texte: str) -> str:
    return hashlib.sha256(texte.encode()).hexdigest()


class FreinConnexion:
    """Bloque un couple (identifiant, adresse IP) après trop d'échecs. En mémoire, par processus."""

    def __init__(self, essais: int = 8, fenetre_s: int = 600) -> None:
        self.essais = essais
        self.fenetre_s = fenetre_s
        self._echecs: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._verrou = threading.Lock()

    def attente(self, cle: tuple[str, str]) -> int:
        """Secondes à attendre avant le prochain essai, 0 si l'essai est permis."""
        limite = time.monotonic() - self.fenetre_s
        with self._verrou:
            recents = [t for t in self._echecs.pop(cle, []) if t > limite]
            if recents:
                self._echecs[cle] = recents
            if len(recents) < self.essais:
                return 0
            return int(recents[0] - limite) + 1

    def noter_echec(self, cle: tuple[str, str]) -> None:
        limite = time.monotonic() - self.fenetre_s
        with self._verrou:
            self._echecs[cle].append(time.monotonic())
            for ancienne in [c for c, temps in self._echecs.items() if temps[-1] <= limite]:
                del self._echecs[ancienne]

    def oublier(self, cle: tuple[str, str]) -> None:
        with self._verrou:
            self._echecs.pop(cle, None)


frein_connexion = FreinConnexion()
