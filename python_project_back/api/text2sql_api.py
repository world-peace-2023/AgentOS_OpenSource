"""
text2SQL API
支持自然语言生成 SQL 语句，连接外部数据库查询
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional

from ai.text2sql_engine import Text2SQLEngine
from utils.db import get_db
from core.middleware import get_current_user
from core.response import success, fail
from services.text2sql_service import Text2SQLService
from services.config_service import ConfigService
from services.permission_service import PermissionService

router = APIRouter(prefix="/text2sql", tags=["text2SQL"])


@router.post("/data-source", summary="创建数据源")
def create_data_source(
    name: str,
    db_type: str,
    host: str,
    port: int,
    username: str,
    password: str,
    database: str,
    schema: Optional[str] = None,
    description: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    创建外部数据库数据源配置
    支持: mysql / postgresql / dm / sqlite / mssql / oracle
    """
    PermissionService.require_menu(db, current_user_id, "text2sql")
    ds = Text2SQLService.create_data_source(
        db, current_user_id, name, db_type, host, port,
        username, password, database, schema, description,
    )
    return success(
        data={"id": ds.id, "name": ds.name, "db_type": ds.db_type},
        msg="数据源创建成功",
    )


@router.get("/data-source", summary="数据源列表")
def list_data_sources(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取当前用户的数据源列表"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    sources = Text2SQLService.list_data_sources(db, current_user_id)
    return success(
        data=[
            {
                "id": s.id,
                "name": s.name,
                "db_type": s.db_type,
                "host": s.host,
                "port": s.port,
                "database": s.database,
                "description": s.description,
                "is_owner": s.user_id == current_user_id,
            }
            for s in sources
        ],
        msg="获取成功",
    )


@router.put("/data-source/{data_source_id}", summary="更新数据源")
def update_data_source(
    data_source_id: int,
    name: str,
    db_type: str,
    host: str,
    port: int,
    username: str,
    password: str,
    database: str,
    schema: Optional[str] = None,
    description: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """更新数据源配置"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    ds = Text2SQLService.update_data_source(
        db, data_source_id, current_user_id,
        name, db_type, host, port, username, password, database, schema, description,
    )
    return success(
        data={"id": ds.id, "name": ds.name, "db_type": ds.db_type},
        msg="数据源更新成功",
    )


@router.delete("/data-source/{data_source_id}", summary="删除数据源")
def delete_data_source(
    data_source_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """删除数据源配置"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    Text2SQLService.delete_data_source(db, data_source_id, current_user_id)
    return success(msg="删除成功")


@router.post("/data-source/test", summary="测试数据源连接（无需保存）")
def test_data_source_raw(
    db_type: str,
    host: str,
    port: int,
    username: str,
    password: str,
    database: str,
    schema: Optional[str] = None,
):
    """根据表单数据直接测试数据库连接，无需先保存"""
    engine = Text2SQLEngine()
    result = engine.test_connection(
        db_type=db_type,
        host=host,
        port=port,
        username=username,
        password=password,
        database=database,
        schema=schema,
    )
    if result.get("success"):
        return success(data=result, msg="连接成功")
    return fail(msg=result.get("message", "连接失败"))


@router.post("/data-source/{data_source_id}/test", summary="测试数据源连接")
def test_data_source(
    data_source_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """测试已保存的数据源是否能正常连接"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    result = Text2SQLService.test_connection(db, current_user_id, data_source_id)
    if result.get("success"):
        return success(data=result, msg="连接成功")
    return fail(msg=result.get("message", "连接失败"))


@router.get("/data-source/{data_source_id}/schema", summary="获取数据源Schema")
def get_schema(
    data_source_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取数据源的表结构信息（含用户自定义注释）"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    schema_info = Text2SQLService.get_schema(db, data_source_id, current_user_id)
    return success(data=schema_info, msg="获取成功")


@router.get("/data-source/{data_source_id}/tables", summary="获取数据源下的所有表")
def list_tables(
    data_source_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取数据源下的所有表名列表"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    tables = Text2SQLService.list_tables(db, data_source_id, current_user_id)
    return success(data=tables, msg="获取成功")


@router.get("/data-source/{data_source_id}/tables/{table_name}/columns", summary="获取表字段信息")
def get_table_columns(
    data_source_id: int,
    table_name: str,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取指定表的字段详情（含用户自定义注释）"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    columns = Text2SQLService.get_table_columns(db, data_source_id, current_user_id, table_name)
    return success(data=columns, msg="获取成功")


@router.get("/data-source/{data_source_id}/tables/{table_name}/data", summary="分页查询表数据")
def get_table_data(
    data_source_id: int,
    table_name: str,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """分页查询指定表的数据（只读）"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    data = Text2SQLService.get_table_data(db, data_source_id, current_user_id, table_name, page, page_size)
    return success(data=data, msg="获取成功")


@router.get("/table-metadata", summary="获取表/字段注释")
def get_table_metadata(
    data_source_id: int,
    table_name: str,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取指定表的用户自定义注释。"""
    PermissionService.require_menu(db, current_user_id, "dictionary")
    metadata = Text2SQLService.get_table_metadata(db, current_user_id, data_source_id, table_name)
    return success(data=metadata, msg="获取成功")


@router.put("/table-metadata", summary="更新表/字段注释")
def update_table_comment(
    data_source_id: int,
    table_name: str,
    column_name: Optional[str] = None,
    comment: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """更新表或字段的用户自定义注释"""
    PermissionService.require_menu(db, current_user_id, "dictionary")
    record = Text2SQLService.update_table_comment(
        db, current_user_id, data_source_id, table_name, column_name, comment,
    )
    return success(
        data={"id": record.id, "table_name": record.table_name, "column_name": record.column_name},
        msg="注释更新成功",
    )


@router.post("/query", summary="自然语言查询")
def text2sql_query(
    data_source_id: int,
    question: str,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    通过自然语言查询数据库
    - 自动生成 SQL
    - 执行查询（只读）
    - 返回结果
    """
    PermissionService.require_menu(db, current_user_id, "text2sql")
    llm_config = ConfigService.get_llm_config(db, current_user_id, "llm")

    result = Text2SQLService.query(
        db, current_user_id, data_source_id, question, llm_config,
    )

    return success(
        data={
            "query_id": result.get("query_id"),
            "sql": result["sql"],
            "result": result["result"],
            "summary": result.get("summary", ""),
            "schema_info": result.get("schema_info"),
            "execution_time_ms": result.get("execution_time_ms"),
        },
        msg="查询成功",
    )


@router.post("/history/{history_id}/analyze", summary="生成查询结果分析")
def analyze_history(
    history_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """按需对已有查询结果进行 AI 分析。"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    llm_config = ConfigService.get_llm_config(db, current_user_id, "llm")
    result = Text2SQLService.analyze_query(db, current_user_id, history_id, llm_config)
    return success(data=result, msg="分析完成")


@router.get("/history", summary="查询历史")
def list_history(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取 text2SQL 查询历史"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    result = Text2SQLService.list_query_history(db, current_user_id, page, page_size)
    return success(data=result, msg="获取成功")


@router.delete("/history/{history_id}", summary="删除查询历史")
def delete_history(
    history_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """删除单条 text2SQL 查询历史"""
    PermissionService.require_menu(db, current_user_id, "text2sql")
    Text2SQLService.delete_query_history(db, current_user_id, history_id)
    return success(msg="删除成功")
