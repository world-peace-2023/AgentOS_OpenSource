"""
Lightweight project smoke check.

This script intentionally imports the FastAPI app without touching external
services beyond normal module initialization. It helps catch broken imports,
missing settings, and route registration regressions early.
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))


def main() -> None:
    try:
        from main import app
    except ModuleNotFoundError as exc:
        missing = exc.name or str(exc)
        raise SystemExit(
            f"Smoke check failed: missing dependency '{missing}'. "
            "Install backend dependencies with: pip install -r requirements.txt"
        ) from exc
    except Exception as exc:
        if exc.__class__.__name__ == "ValidationError":
            raise SystemExit(
                "Smoke check failed: settings validation error. "
                "Check python_project_back/.env or create it from .env.example."
            ) from exc
        raise

    routes = sorted(
        route.path
        for route in app.routes
        if getattr(route, "path", None)
    )
    required_routes = {
        "/agent/chat",
        "/agent/chat/stream",
        "/rag/chat",
        "/text2sql/query",
        "/wiki/categories",
        "/wiki/entries",
        "/wiki/entries/{entry_id}/versions",
        "/wiki/entries/{entry_id}/versions/{version_id}/restore",
        "/permissions/me/menus",
        "/config/llm",
        "/feedback",
    }
    missing_routes = sorted(required_routes - set(routes))
    if missing_routes:
        raise SystemExit("Smoke check failed: missing routes:\n" + "\n".join(f"- {path}" for path in missing_routes))

    from services.permission_service import PermissionService
    from services.agent_service import AgentService
    from db_models.schemas import AgentChatRequest

    menu_keys = set(PermissionService.valid_menu_keys())
    required_menus = {"home", "agent", "chat", "knowledge", "text2sql", "wiki", "config", "permissions"}
    missing_menus = sorted(required_menus - menu_keys)
    if missing_menus:
        raise SystemExit("Smoke check failed: missing permission menus:\n" + "\n".join(f"- {key}" for key in missing_menus))

    intent_cases = [
        (AgentChatRequest(message="解释一下数据挖掘是什么"), "wiki"),
        (AgentChatRequest(message="根据知识库总结这份文档", kb_id=1), "rag"),
        (AgentChatRequest(message="查询订单数量", data_source_id=1), "text2sql"),
        (AgentChatRequest(message="将所有商品包含键盘的都展示出来", data_source_id=1), "text2sql"),
        (AgentChatRequest(message="帮我写一段说明"), "chat"),
    ]
    for req, expected in intent_cases:
        actual = AgentService.classify_intent(req)
        if actual != expected:
            raise SystemExit(f"Smoke check failed: intent expected {expected}, got {actual} for {req.message!r}")

    print(f"Smoke check passed. Registered routes: {len(routes)}")
    for path in routes:
        print(f"- {path}")


if __name__ == "__main__":
    main()
