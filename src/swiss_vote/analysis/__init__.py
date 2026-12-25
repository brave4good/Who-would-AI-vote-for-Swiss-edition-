"""Analysis layer: reads result JSONL files, never writes to them.

Kept apart from data collection on purpose: nothing here imports the runner,
the clients or the tasks, so an analysis can be rerun on frozen result files
without calling a model. Standard library only.
"""

from .tables import call_rows, load_rows, vote_rows
from .summary import summarize, wilson

__all__ = ["call_rows", "load_rows", "summarize", "vote_rows", "wilson"]
