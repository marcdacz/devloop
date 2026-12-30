def extension(path: str) -> str:
    """Return final lower-case suffix including the dot; else empty string."""
    return path.rsplit('.', 1)[-1].lower()
