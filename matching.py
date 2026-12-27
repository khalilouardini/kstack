import fnmatch


def matches(path, glob):
    return fnmatch.fnmatchcase(path, glob)


def first_matching_path(paths, globs):
    """First path any glob matches under fnmatch, where `*` also crosses `/`."""
    for path in paths:
        if any(fnmatch.fnmatchcase(path, glob) for glob in globs):
            return path
    return None
