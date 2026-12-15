"""Turn free text into a form that can be compared."""

import re
import unicodedata

URL = re.compile(r"https?://\S+")
WORD = re.compile(r"\w+")

# Words that say nothing about a place. "restaurant" was chosen for the provided data.
# "a" is not here, because it tells "Room A" from "Room B".
GENERIC_WORDS = {"the", "an", "and", "of", "restaurant"}


def letters_only(text: str) -> str:
    """Reduce "José O'Brien" to "joseobrien"."""
    # NFKD splits "é" into "e" and a separate accent, which isalpha() then removes.
    decomposed = unicodedata.normalize("NFKD", text).lower()
    return "".join(character for character in decomposed if character.isalpha())


def words_in(text: str) -> set[str]:
    """Split text into words. A link counts as one word, so two different links never match."""
    links = set(URL.findall(text))
    text_without_links = URL.sub("", text).lower()
    words = set(WORD.findall(text_without_links))
    return links | (words - GENERIC_WORDS)
