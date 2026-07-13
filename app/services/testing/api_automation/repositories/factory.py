from functools import lru_cache

from app.settings import settings
from app.services.testing.api_automation.repositories.database import DatabaseApiTestingRepository
from app.services.testing.api_automation.repositories.memory import MemoryApiTestingRepository


@lru_cache
def get_api_testing_repository():
    storage = (settings.API_TESTING_STORAGE or "database").strip().lower()
    if storage == "database":
        return DatabaseApiTestingRepository()
    return MemoryApiTestingRepository()
