from functools import lru_cache

from app.settings import settings
from app.services.testing.repositories.base import TestingPlatformRepository
from app.services.testing.repositories.memory import MemoryTestingPlatformRepository


@lru_cache
def get_testing_platform_repository() -> TestingPlatformRepository:
    storage = (settings.TESTING_STORAGE or "database").strip().lower()
    if storage == "database":
        from app.services.testing.repositories.database import DatabaseTestingPlatformRepository

        return DatabaseTestingPlatformRepository()
    return MemoryTestingPlatformRepository()
