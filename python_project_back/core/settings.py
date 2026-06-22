"""
项目全局配置
通过 pydantic-settings 从 .env 文件读取环境变量，**不内置任何默认值**
所有配置必须在 .env 文件中显式声明
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """项目配置类，所有配置项必须从环境变量/.env 文件读取"""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ========== 项目基础 ==========
    PROJECT_NAME: str
    ENV: str
    DEBUG: bool

    # ========== PostgreSQL 数据库 ==========
    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASSWORD: str
    DB_NAME: str

    @property
    def database_url(self) -> str:
        """拼接 PostgreSQL 连接字符串"""
        return (
            f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    # ========== Redis ==========
    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_PASSWORD: str = ""
    REDIS_DB: int

    # ========== MinIO ==========
    MINIO_ENDPOINT: str
    MINIO_ACCESS_KEY: str
    MINIO_SECRET_KEY: str
    MINIO_BUCKET_NAME: str
    MINIO_SECURE: bool

    # ========== 通义千问 ==========
    QWEN_API_KEY: str = ""
    QWEN_BASE_URL: str
    QWEN_MODEL: str

    # ========== 默认 LLM 配置 ==========
    LLM_PROVIDER: str = "ollama"
    LLM_MODEL: str = "qwen2:7b-32k"
    LLM_API_KEY: str = "sk-no-key-required"
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_MAX_TOKENS: int = 4096
    LLM_TEMPERATURE: float = 0.7
    LLM_TIMEOUT: int = 180

    # ========== 默认 Embedding 配置 ==========
    EMBEDDING_PROVIDER: str = "ollama"
    EMBEDDING_MODEL: str = "bge-m3:latest"
    EMBEDDING_API_KEY: str = "sk-no-key-required"
    EMBEDDING_BASE_URL: str = "http://localhost:11434/v1"

    # ========== JWT ==========
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    # ========== 邮箱（可选）==========
    MAIL_SERVER: str = "smtp.qq.com"
    MAIL_PORT: int = 587
    MAIL_USER: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_USE_TLS: bool = True


# 全局唯一配置实例（首次导入时从 .env 加载，缺少字段会立即报错）
settings = Settings()
