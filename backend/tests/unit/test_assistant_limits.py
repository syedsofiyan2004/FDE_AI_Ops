import asyncio

import pytest

from app.modules.assistant.limits import AssistantBusyError, AssistantLimit


async def test_sliding_window_admits_only_at_the_boundary() -> None:
    now = 0.0
    gate = AssistantLimit(2, 1, clock=lambda: now)
    async with gate.admit():
        pass
    now = 5
    async with gate.admit():
        pass
    now = 59.5
    with pytest.raises(AssistantBusyError) as error:
        async with gate.admit():
            pytest.fail("the rate-limited request was admitted")
    assert error.value.retry_after_seconds == 1
    now = 60
    async with gate.admit():
        pass
    with pytest.raises(AssistantBusyError) as error:
        async with gate.admit():
            pytest.fail("the later start must still be counted")
    assert error.value.retry_after_seconds == 5


async def test_in_flight_slot_released_on_cancellation() -> None:
    gate = AssistantLimit(10, 1)
    started = asyncio.Event()

    async def hold_slot() -> None:
        async with gate.admit():
            started.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(hold_slot())
    await started.wait()
    try:
        with pytest.raises(AssistantBusyError) as error:
            async with gate.admit():
                pytest.fail("the occupied slot was admitted")
        assert error.value.retry_after_seconds == 1
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    async with gate.admit():
        pass
