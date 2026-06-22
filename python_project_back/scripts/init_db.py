"""
数据库初始化脚本
用法：python scripts/init_db.py
功能：创建所有数据表（如果不存在）
"""
import sys
from pathlib import Path

# 将项目根目录加入路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.db import engine
from db_models.db_models import Base


def init_database():
    """创建所有表"""
    print("正在初始化数据库...")
    print(f"数据库 URL: {engine.url}")

    try:
        Base.metadata.create_all(bind=engine)
        print("所有表创建成功！")
    except Exception as e:
        print(f"创建表失败: {e}")
        raise


if __name__ == "__main__":
    init_database()
