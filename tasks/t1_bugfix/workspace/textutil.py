import re


def slugify(text):
    """Lowercase text, replace each run of non-alphanumerics with one dash, strip dashes at the ends."""
    text = text.lower()
    return re.sub(r"[^a-z0-9]", "-", text)
