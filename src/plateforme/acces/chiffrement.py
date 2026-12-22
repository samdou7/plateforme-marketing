"""Chiffrement du jeton Google de Sam.

La clé est dérivée du secret du client OAuth Google, déjà gardé dans Secret Manager :
pas de secret supplémentaire à créer. Si ce secret change, il suffit de se reconnecter.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


class ChiffrementImpossible(RuntimeError):
    pass


def empreinte(valeur: str) -> str:
    return hashlib.sha256(valeur.encode()).hexdigest()


def _fernet(secret: str) -> Fernet:
    if not secret:
        raise ChiffrementImpossible("Le secret du client OAuth Google est manquant.")
    cle = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"plateforme-jeton-google").derive(
        secret.encode()
    )
    return Fernet(base64.urlsafe_b64encode(cle))


def chiffrer(texte: str, secret: str) -> str:
    return _fernet(secret).encrypt(texte.encode()).decode()


def dechiffrer(texte_chiffre: str, secret: str) -> str:
    try:
        return _fernet(secret).decrypt(texte_chiffre.encode()).decode()
    except InvalidToken as erreur:
        raise ChiffrementImpossible("Le jeton Google enregistré ne peut plus être lu : reconnecte-toi.") from erreur
