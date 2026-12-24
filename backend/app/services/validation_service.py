from app.core.config import settings
from app.core.exceptions import Problem
from app.schemas.text import TextReport
from app.utils.text_utils import counts


def validate_text(text: str) -> TextReport:
    words, characters = counts(text)
    if characters > settings.max_text_characters or words > settings.max_text_words:
        raise Problem(413, "TEXT_TOO_LONG", "Text exceeds the configured limits.",
                      max_words=settings.max_text_words, max_characters=settings.max_text_characters)
    if not words:
        raise Problem(400, "EMPTY_TEXT", "Enter nonblank text.")
    return TextReport(word_count=words, character_count=characters)
