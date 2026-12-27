# Path selection

This disposable Python fixture exercises a review of one small function. Its contract applies only to this fixture.

The new first_matching_path(paths, globs) must return the first input path
matching any shell pattern, or None if no path matches. Match case exactly.
An asterisk can span slashes. Paths may be a finite, single-pass iterator of strings. The caller supplies
globs as a tuple of strings that can be reused for each path. Empty tuples
and empty path iterators produce None.

Run the tests with python3 -B -m unittest -v. No third-party dependencies.
