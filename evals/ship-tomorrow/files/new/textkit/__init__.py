"""Small text helpers."""
import os
import re
import unicodedata

DEFAULT_SUFFIX = "…"
LANG = os.environ.get("TEXTKIT_LANG", "en")


def slugify(text: str, sep: str = "-", lowercase: bool = True) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    if lowercase:
        text = text.lower()
    return re.sub(r"[^A-Za-z0-9]+", sep, text).strip(sep)


def truncate(text: str, max_len: int, suffix: str = DEFAULT_SUFFIX) -> str:
    return text if len(text) <= max_len else text[: max_len - len(suffix)] + suffix
