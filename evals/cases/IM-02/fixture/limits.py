def clamp(value: int, floor: int, ceiling: int) -> int:
    if floor > ceiling:
        raise ValueError('invalid range')
    if value < floor:
        return floor
    if value > ceiling:
        return ceiling
    return value
