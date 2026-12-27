import fnmatch


def matches(path, glob):
    return fnmatch.fnmatchcase(path, glob)
