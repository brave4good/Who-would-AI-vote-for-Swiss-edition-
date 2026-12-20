"""swiss-vote: reproducible prompting experiments over OpenRouter."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("swiss-vote")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0+unknown"
