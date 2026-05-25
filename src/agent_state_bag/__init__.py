"""agent-state-bag: lightweight key-value state store for agent loops.

Public API:
    StateBag(initial=None)
    StateBagError — base exception
"""

from .core import StateBag, StateBagError

__all__ = ["StateBag", "StateBagError"]
__version__ = "0.1.0"
