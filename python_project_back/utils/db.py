"""
数据库连接管理
使用 SQLAlchemy 2.0 异步风格（兼容同步会话工厂）
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool

from core.settings import settings

# 创建数据库引擎
# echo=False: 不打印 SQL 日志（生产环境建议关闭）
# pool_size=10: 连接池大小
# max_overflow=20: 超出 pool_size 后允许的最大额外连接
# pool_recycle=3600: 连接 1 小时后自动回收，防止数据库断开
engine = create_engine(
    settings.database_url,
    echo=settings.DEBUG,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
    pool_pre_ping=True,
)

# 会话工厂
# autocommit=False: 手动控制事务提交（更安全）
# autoflush=False: 手动控制数据刷新
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Session:
    """
    FastAPI 依赖项：每次请求自动获取数据库会话
    请求结束后自动关闭连接，避免连接泄露
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
