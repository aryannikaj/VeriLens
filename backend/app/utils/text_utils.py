def counts(text: str) -> tuple[int, int]:
    """Count whitespace-delimited words and original Unicode code points."""
    return len(text.split()), len(text)
