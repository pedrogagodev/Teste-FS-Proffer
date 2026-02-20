import importlib


def test_redis_asyncio_dependency_is_installed():
    mod = importlib.import_module("redis.asyncio")
    assert mod is not None
