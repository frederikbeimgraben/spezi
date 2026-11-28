"""The base class of the exceptions of spezi.

It follows (spec github.com/frederikbeimgraben/spezi-python:000011).
"""


class SpeziError(Exception):
    """An expected error of spezi. The command line shows its message without a traceback."""
