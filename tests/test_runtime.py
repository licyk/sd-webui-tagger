"""One lifespan for the whole process, closed exactly once."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

from fastapi import FastAPI

from sd_webui_tagger.runtime import MountedRuntime


def test_concurrent_first_requests_have_one_lifespan():
    events = []

    @asynccontextmanager
    async def lifespan(_app):
        events.append("start")
        try:
            yield
        finally:
            events.append("stop")

    def factory():
        events.append("build")
        return FastAPI(lifespan=lifespan)

    runtime = MountedRuntime(factory)

    async def run():
        await asyncio.gather(*(runtime.ensure_started() for _ in range(10)))
        assert events == ["build", "start"]
        await runtime.shutdown()
        await runtime.shutdown()

    asyncio.run(run())
    assert events == ["build", "start", "stop"]


def test_the_loop_cancelling_the_task_closes_the_child():
    events = []

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            events.append("stop")

    runtime = MountedRuntime(lambda: FastAPI(lifespan=lifespan))
    asyncio.run(runtime.ensure_started())  # asyncio.run cancels outstanding tasks on exit.
    assert events == ["stop"]
    runtime.unload()
    assert events == ["stop"]


def test_a_failed_start_is_reported_once_and_not_retried(caplog):
    calls = []

    def factory():
        calls.append(1)
        raise ImportError("missing library")

    runtime = MountedRuntime(factory)

    async def run():
        await runtime.ensure_started()
        await runtime.ensure_started()

    asyncio.run(run())
    assert len(calls) == 1 and runtime.error and runtime.closed
    assert "missing library" in caplog.text


def test_a_closed_runtime_answers_503():
    from starlette.testclient import TestClient

    runtime = MountedRuntime(lambda: SimpleNamespace())
    runtime.closed = True
    app = FastAPI()

    async def lifespan(_app):
        yield

    app.mount("/tagger", runtime)
    with TestClient(app) as client:
        assert client.get("/tagger/").status_code == 503
