"""Keeps Garmin keys unreadable in the database and its backups."""

from base64 import urlsafe_b64encode

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


class KeyUnreadable(Exception):
    def __init__(self) -> None:
        super().__init__("The app's secret key has changed, so it can't read your Garmin key. Add it again.")


class KeyBox:
    def __init__(self, secret_key: str) -> None:
        # Separate from anything else that SECRET_KEY might be used for later.
        derived = HKDF(algorithm=SHA256(), length=32, salt=None, info=b"garmin keys").derive(secret_key.encode())
        self.fernet = Fernet(urlsafe_b64encode(derived))

    def encrypt(self, key: str) -> str:
        return self.fernet.encrypt(key.encode()).decode()

    def decrypt(self, encrypted: str) -> str:
        try:
            return self.fernet.decrypt(encrypted).decode()
        except InvalidToken as error:
            raise KeyUnreadable from error
