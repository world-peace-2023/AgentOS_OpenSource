"""Smoke check for Text2SQL SQLGuard."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from ai.sql_guard import SQLGuard, add_limit


ALLOW = [
    "select * from orders",
    "SELECT name, count(*) FROM users GROUP BY name",
    "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent",
    "select 'drop table users' as harmless_text",
]

DENY = [
    "delete from users",
    "select * from users; drop table users;",
    "insert into users(id) values(1)",
    "select * into outfile '/tmp/a' from users",
    "select pg_sleep(10)",
    "select * from information_schema.tables",
    "with x as (delete from users returning *) select * from x",
]


def main() -> None:
    failures = []
    for sql in ALLOW:
        result = SQLGuard.validate(sql)
        if not result.allowed:
            failures.append(f"should allow: {sql} -> {result.reasons}")

    for sql in DENY:
        result = SQLGuard.validate(sql)
        if result.allowed:
            failures.append(f"should deny: {sql}")

    limited = add_limit("select * from users", "mysql", 50)
    if limited.lower() != "select * from users limit 50":
        failures.append(f"limit failed: {limited}")

    if failures:
        raise SystemExit("\n".join(failures))
    print("SQLGuard check passed")


if __name__ == "__main__":
    main()
