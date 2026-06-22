"""Clear cached runtime model configs from Redis."""
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from utils.redis_util import redis_client


def main() -> None:
    if redis_client.client is None:
        print("Redis is not connected; in-memory cache will be reset on process restart.")
        return

    pattern = redis_client._key("user:*:config:*")
    keys = list(redis_client.client.scan_iter(match=pattern))
    if keys:
        redis_client.client.delete(*keys)
    print(f"Cleared {len(keys)} model config cache key(s).")


if __name__ == "__main__":
    main()
