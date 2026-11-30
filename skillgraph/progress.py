"""Small, flushed progress messages that leave stdout available for results."""

import sys
from contextlib import contextmanager
from time import perf_counter


@contextmanager
def progress(label: str):
    started = perf_counter()
    print(f"{label}...", file=sys.stderr, flush=True)
    try:
        yield
    except BaseException:
        print(
            f"{label}: failed ({perf_counter() - started:.2f}s)",
            file=sys.stderr,
            flush=True,
        )
        raise
    else:
        print(
            f"{label}: done ({perf_counter() - started:.2f}s)",
            file=sys.stderr,
            flush=True,
        )
