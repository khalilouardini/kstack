# Disposable review fixture

A time window includes the start and excludes the end. Adjacent windows must
never both count the same event. Timestamps are integers.

Run the checks with `python3 -B -m unittest -v`. Review identities are supplied
by the local kstack configuration. These throwaway branches are for testing
only and must never be merged.
