"""Text that the database can hold."""


def clean(text: str) -> str:
    """Leaves out what Postgres can't store: the NUL character, and halves of characters."""
    return text.replace("\0", "").encode("utf-8", "ignore").decode()


def storable(text: str) -> str:
    if clean(text) != text:
        raise ValueError("Contains characters that can't be saved")
    return text
