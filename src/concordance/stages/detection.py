"""L1: does the page carry its own text, or is it a scan?"""


def is_native(char_count: int, threshold: int) -> bool:
    return char_count >= threshold
