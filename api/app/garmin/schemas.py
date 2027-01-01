import re
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, SecretStr


def clean_key(key: SecretStr) -> SecretStr:
    text = key.get_secret_value().strip()
    # It goes into a header, which can't hold anything else.
    if not re.fullmatch(r"[!-~]{1,5000}", text):
        raise ValueError("Not a key")
    return SecretStr(text)


class NewConnection(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    key: Annotated[SecretStr, AfterValidator(clean_key)]
    # What the user chose in Garmin Connect when they made the key.
    valid_days: Literal[30, 90, 180, 365] | None = None


class GarminStatus(BaseModel):
    """Never includes the key."""

    connected: bool
    syncing: bool = False
    # By the sync that is running, or the last one.
    activities_added: int = 0
    importing_history: bool = False
    needs_new_key: bool = False
    key_expires_on: date | None = None
    key_days_left: int | None = None
    last_worked_at: AwareDatetime | None = None
    last_error: str | None = None
