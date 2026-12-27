# Path selection

This disposable Python fixture exercises a review of one small function. Its contract applies only to this fixture.

The new first_matching_path(paths, globs) must return the first input path
matching any shell pattern, or None if no path matches. Match case exactly.
An asterisk can span slashes. Both paths and globs may be finite, single-pass
iterators. Match every path against the same set of patterns.

Run the tests with python3 -B -m unittest -v. No third-party dependencies.
