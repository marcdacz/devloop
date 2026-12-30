def extension(path: str) -> str:
    """Return the lower-case suffix including the dot."""
    return path.rsplit('.', 1)[-1].lower()
