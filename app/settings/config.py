import os
import typing

from pydantic_settings import BaseSettings
from pydantic_settings import SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    VERSION: str = "0.1.0"
    APP_TITLE: str = "Vue FastAPI Admin"
    PROJECT_NAME: str = "Vue FastAPI Admin"
    APP_DESCRIPTION: str = "Description"

    CORS_ORIGINS: typing.List = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: typing.List = ["*"]
    CORS_ALLOW_HEADERS: typing.List = ["*"]

    DEBUG: bool = True

    PROJECT_ROOT: str = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
    BASE_DIR: str = os.path.abspath(os.path.join(PROJECT_ROOT, os.pardir))
    LOGS_ROOT: str = os.path.join(BASE_DIR, "app/logs")
    SECRET_KEY: str = "3488a63e1765035d386f05409663f55c83bfae3b3c61a932744b20ad14244dcf"  # openssl rand -hex 32
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 day
    JWT_REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 30  # 30 day
    AUTH_MODE: str = "local"
    UPSTREAM_AUTH_BASE_URL: str = "https://devadmin.dev6688.me"
    UPSTREAM_AUTH_LOGIN_PATH: str = "/admin/system/employee/login"
    UPSTREAM_AUTH_SYSTEM: str = "main-admin"
    UPSTREAM_AUTH_SUBMIT_MODE: str = "form_urlencoded"
    UPSTREAM_AUTH_TIMEOUT_MS: int = 10000
    TORTOISE_ORM: dict = {
        "connections": {
            # SQLite configuration
            "sqlite": {
                "engine": "tortoise.backends.sqlite",
                "credentials": {"file_path": f"{BASE_DIR}/db.sqlite3"},  # Path to SQLite database file
            },
            # MySQL/MariaDB configuration
            # Install with: tortoise-orm[asyncmy]
            # "mysql": {
            #     "engine": "tortoise.backends.mysql",
            #     "credentials": {
            #         "host": "localhost",  # Database host address
            #         "port": 3306,  # Database port
            #         "user": "yourusername",  # Database username
            #         "password": "yourpassword",  # Database password
            #         "database": "yourdatabase",  # Database name
            #     },
            # },
            # PostgreSQL configuration
            # Install with: tortoise-orm[asyncpg]
            # "postgres": {
            #     "engine": "tortoise.backends.asyncpg",
            #     "credentials": {
            #         "host": "localhost",  # Database host address
            #         "port": 5432,  # Database port
            #         "user": "yourusername",  # Database username
            #         "password": "yourpassword",  # Database password
            #         "database": "yourdatabase",  # Database name
            #     },
            # },
            # MSSQL/Oracle configuration
            # Install with: tortoise-orm[asyncodbc]
            # "oracle": {
            #     "engine": "tortoise.backends.asyncodbc",
            #     "credentials": {
            #         "host": "localhost",  # Database host address
            #         "port": 1433,  # Database port
            #         "user": "yourusername",  # Database username
            #         "password": "yourpassword",  # Database password
            #         "database": "yourdatabase",  # Database name
            #     },
            # },
            # SQLServer configuration
            # Install with: tortoise-orm[asyncodbc]
            # "sqlserver": {
            #     "engine": "tortoise.backends.asyncodbc",
            #     "credentials": {
            #         "host": "localhost",  # Database host address
            #         "port": 1433,  # Database port
            #         "user": "yourusername",  # Database username
            #         "password": "yourpassword",  # Database password
            #         "database": "yourdatabase",  # Database name
            #     },
            # },
        },
        "apps": {
            "models": {
                "models": ["app.models", "aerich.models"],
                "default_connection": "sqlite",
            },
        },
        "use_tz": False,  # Whether to use timezone-aware datetimes
        "timezone": "Asia/Shanghai",  # Timezone setting
    }
    DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    
    # 机器人API配置 - 环境到URL的映射
    # key 使用简短编码：test / pre / prod，方便前后端统一
    ROBOT_API_URL_TEST: str = "https://openapi.dev6688.me/open-api"
    ROBOT_API_URL_PRE: str = "https://fapi.alpha-ex.org/open-api"
    ROBOT_API_URLS: dict = {
        "test": ROBOT_API_URL_TEST,
        "pre": ROBOT_API_URL_PRE,  # 预发布
        # "prod": "",  # 线上（如有需要再开启）
    }
    
    # 默认API基础URL（兼容旧配置）
    ROBOT_API_BASE_URL: str = ""

    # 测试平台存储：memory（默认）| database（待实现 Tortoise 仓储）
    TESTING_STORAGE: str = "database"

    # API 自动化测试
    API_TESTING_STORAGE: str = "database"
    API_TEST_TIMEOUT_MS: int = 30000
    API_TEST_ALLOW_ANY_HOST: bool = True
    API_TEST_ALLOWED_HOSTS: typing.List[str] = ["127.0.0.1", "localhost"]

    # LLM 生成配置（OpenAI 兼容接口）
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    # 可选：按 provider 单独配置（开启后会按 model 自动路由）
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_API_KEY: str = ""
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_API_KEY: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    GEMINI_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_API_KEY: str = ""
    LLM_TIMEOUT_MS: int = 30000
    LLM_RETRY_MAX_ATTEMPTS: int = 3
    LLM_RETRY_BASE_DELAY_MS: int = 1000
    LLM_PIPELINE_MAX_CONCURRENCY: int = 1
    LLM_MIN_REQUEST_INTERVAL_MS: int = 0
    # 为 true 时，每次调用 LLM 会在服务端日志打印完整 system / user（含需求正文）；生产建议 false
    LLM_LOG_PROMPTS: bool = True


settings = Settings()
settings.ROBOT_API_URLS = {
    "test": settings.ROBOT_API_URL_TEST,
    "pre": settings.ROBOT_API_URL_PRE,
}
