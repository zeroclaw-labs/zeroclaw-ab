def parse_duration(text):
    """Parse a duration such as "1h30m", "45s", "2h" or "1h2m3s" into whole seconds.

    The units are h, m and s. Each unit may appear at most once, in that order,
    with a non-negative integer before it. Surrounding whitespace is ignored.
    Anything else, including an empty string, raises ValueError.
    """
    raise NotImplementedError
