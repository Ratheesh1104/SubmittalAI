"""LRU cache for frequently accessed parent documents."""

from __future__ import annotations

from collections import OrderedDict

from models.parent_document import ParentDocument


class LRUParentCache:

    def __init__(self, max_size: int = 128) -> None:
        self._max_size = max_size
        self._cache: OrderedDict[str, ParentDocument] = OrderedDict()

    def get(self, parent_id: str) -> ParentDocument | None:
        if parent_id not in self._cache:
            return None
        self._cache.move_to_end(parent_id)
        return self._cache[parent_id]

    def put(self, parent: ParentDocument) -> None:
        self._cache[parent.parent_id] = parent
        self._cache.move_to_end(parent.parent_id)
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

    def clear(self) -> None:
        self._cache.clear()
