"""Small text helpers."""
import os
import re
import unicodedata

DEFAULT_SUFFIX = "..."
LOCALE = os.environ.get("TEXTKIT_LOCALE", "en")


def slugify(text, separator="-"):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", separator, text.lower()).strip(separator)


def truncate(text, length, suffix=DEFAULT_SUFFIX):
    return text if len(text) <= length else text[: length - len(suffix)] + suffix


def strip_html(text):
    return re.sub(r"<[^>]+>", "", text)
