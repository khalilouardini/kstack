def contains(start, end, timestamp):
    """Return whether the event belongs to the half-open window."""
    return start <= timestamp < end
