from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from math import ceil
from time import monotonic

from app.core.errors import AppError


class AssistantBusyError(AppError):
    status_code = 429
    code = "assistant_rate_limited"
    public_message = "The assistant is busy. Wait a moment, then try again."

    def __init__(self, wait: int) -> None:
        super().__init__()
        self.retry_after_seconds = wait


class AssistantLimit:
    """Installation-wide admission control for the single local API worker."""

    def __init__(
        self, starts_per_minute: int, concurrent: int, *, clock: Callable[[], float] = monotonic
    ) -> None:
        self._limit = starts_per_minute
        self._concurrent = concurrent
        self._clock = clock
        self._starts: deque[float] = deque()
        self._in_flight = 0

    @asynccontextmanager
    async def admit(self) -> AsyncIterator[None]:
        # No await between checking and reserving capacity on the worker's event loop.
        now = self._clock()
        while self._starts and self._starts[0] <= now - 60:
            self._starts.popleft()
        if len(self._starts) >= self._limit:
            raise AssistantBusyError(max(1, ceil(self._starts[0] + 60 - now)))
        if self._in_flight >= self._concurrent:
            raise AssistantBusyError(1)
        self._starts.append(now)
        self._in_flight += 1
        try:
            yield
        finally:
            self._in_flight -= 1
