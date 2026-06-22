"""
text2SQL 服务
封装 text2SQL 引擎的业务逻辑，处理数据源管理和查询历史
"""
import json
import time
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from core.exceptions import BizException, NotFoundException
from db_models.db_models import DataSource, Text2SQLQuery, TableMetadata
from ai.text2sql_engine import Text2SQLEngine
from services.audit_service import AuditService
from services.config_service import ConfigService
from services.permission_service import PermissionService


class Text2SQLService:
    """text2SQL 服务"""

    _schema_cache: Dict[str, Dict[str, Any]] = {}
    _schema_cache_ttl_seconds = 600

    @staticmethod
    def _schema_cache_key(ds: DataSource) -> str:
        updated = ds.updated_at.isoformat() if ds.updated_at else ""
        return f"{ds.id}:{ds.db_type}:{ds.host}:{ds.port}:{ds.database}:{ds.schema_name or ''}:{updated}"

    @staticmethod
    def _get_cached_schema(db: Session, engine: Text2SQLEngine, ds: DataSource, user_id: int) -> Dict[str, Any]:
        key = f"{Text2SQLService._schema_cache_key(ds)}:{user_id}"
        cached = Text2SQLService._schema_cache.get(key)
        now = time.time()
        if cached and now - cached.get("created_at", 0) < Text2SQLService._schema_cache_ttl_seconds:
            return cached["schema"]
        schema_info = engine.get_schema_info(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            schema=ds.schema_name,
        )
        comment_map = Text2SQLService._get_comment_map(db, user_id, ds.id)
        for table in schema_info.get("tables", []):
            table_name = table["name"]
            table["user_comment"] = comment_map.get(f"{table_name}.", "")
            for col in table.get("columns", []):
                col["user_comment"] = comment_map.get(f"{table_name}.{col['name']}", "")
        Text2SQLService._schema_cache = {
            cache_key: value
            for cache_key, value in Text2SQLService._schema_cache.items()
            if not cache_key.startswith(f"{ds.id}:")
        }
        Text2SQLService._schema_cache[key] = {"schema": schema_info, "created_at": now}
        return schema_info

    @staticmethod
    def create_data_source(
        db: Session,
        user_id: int,
        name: str,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
        description: Optional[str] = None,
    ) -> DataSource:
        """创建外部数据源配置"""
        ds = DataSource(
            user_id=user_id,
            name=name,
            db_type=db_type.lower(),
            host=host,
            port=port,
            username=username,
            password=password,
            database=database,
            schema_name=schema,
            description=description,
            is_active=True,
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)
        return ds

    @staticmethod
    def list_data_sources(db: Session, user_id: int) -> List[DataSource]:
        """列出用户的数据源"""
        if PermissionService.is_admin(db, user_id):
            return db.query(DataSource).filter(
                DataSource.is_active == True,
            ).order_by(DataSource.created_at.desc()).all()
        granted_ids = PermissionService.accessible_resource_ids(
            db, user_id, PermissionService.DATA_SOURCE,
        )
        return db.query(DataSource).filter(
            (DataSource.user_id == user_id) | (DataSource.id.in_(granted_ids)),
            DataSource.is_active == True,
        ).order_by(DataSource.created_at.desc()).all()

    @staticmethod
    def get_data_source(db: Session, data_source_id: int, user_id: int) -> DataSource:
        """获取数据源详情"""
        PermissionService.require_read(db, user_id, PermissionService.DATA_SOURCE, data_source_id)
        ds = db.query(DataSource).filter(DataSource.id == data_source_id).first()
        if not ds:
            raise NotFoundException("数据源不存在")
        return ds

    @staticmethod
    def update_data_source(
        db: Session,
        data_source_id: int,
        user_id: int,
        name: str,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
        description: Optional[str] = None,
    ) -> DataSource:
        """更新数据源配置"""
        PermissionService.require_owner(db, user_id, PermissionService.DATA_SOURCE, data_source_id)
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        ds.name = name
        ds.db_type = db_type.lower()
        ds.host = host
        ds.port = port
        ds.username = username
        ds.password = password
        ds.database = database
        ds.schema_name = schema
        ds.description = description
        db.commit()
        db.refresh(ds)
        return ds

    @staticmethod
    def delete_data_source(db: Session, data_source_id: int, user_id: int) -> None:
        """删除数据源（软删除）"""
        PermissionService.require_owner(db, user_id, PermissionService.DATA_SOURCE, data_source_id)
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        ds.is_active = False
        db.commit()

    @staticmethod
    def get_schema(db: Session, data_source_id: int, user_id: int) -> Dict[str, Any]:
        """获取数据源的 Schema 信息（合并用户自定义注释）"""
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)

        engine = Text2SQLEngine()
        schema_info = engine.get_schema_info(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            schema=ds.schema_name,
        )

        # 合并用户自定义注释
        comment_map = Text2SQLService._get_comment_map(db, user_id, data_source_id)
        for table in schema_info.get("tables", []):
            table_name = table["name"]
            table_comment = comment_map.get(f"{table_name}.", "")
            if table_comment:
                table["user_comment"] = table_comment
            for col in table.get("columns", []):
                col_comment = comment_map.get(f"{table_name}.{col['name']}", "")
                if col_comment:
                    col["user_comment"] = col_comment
        return schema_info

    @staticmethod
    def list_tables(db: Session, data_source_id: int, user_id: int) -> List[str]:
        """获取数据源下的所有表名"""
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        engine = Text2SQLEngine()
        return engine.list_tables(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            schema=ds.schema_name,
        )

    @staticmethod
    def get_table_columns(db: Session, data_source_id: int, user_id: int, table_name: str) -> List[Dict[str, Any]]:
        """获取表的字段详情（含用户自定义注释）"""
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        engine = Text2SQLEngine()
        columns = engine.get_table_columns(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            table_name=table_name,
            schema=ds.schema_name,
        )
        # 合并用户注释
        comment_map = Text2SQLService._get_comment_map(db, user_id, data_source_id)
        for col in columns:
            user_comment = comment_map.get(f"{table_name}.{col['name']}", "")
            if user_comment:
                col["user_comment"] = user_comment
        return columns

    @staticmethod
    def get_table_data(db: Session, data_source_id: int, user_id: int, table_name: str, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        """分页查询表数据（只读）"""
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        engine = Text2SQLEngine()
        return engine.get_table_data(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            table_name=table_name,
            schema=ds.schema_name,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def update_table_comment(
        db: Session,
        user_id: int,
        data_source_id: int,
        table_name: str,
        column_name: Optional[str],
        comment: Optional[str],
    ) -> TableMetadata:
        """更新表/字段注释"""
        record = db.query(TableMetadata).filter(
            TableMetadata.user_id == user_id,
            TableMetadata.data_source_id == data_source_id,
            TableMetadata.table_name == table_name,
            TableMetadata.column_name == column_name,
        ).first()

        if record:
            record.comment = comment
        else:
            record = TableMetadata(
                user_id=user_id,
                data_source_id=data_source_id,
                table_name=table_name,
                column_name=column_name,
                comment=comment,
            )
            db.add(record)
        db.commit()
        Text2SQLService._schema_cache = {
            cache_key: value
            for cache_key, value in Text2SQLService._schema_cache.items()
            if not cache_key.startswith(f"{data_source_id}:")
        }
        db.refresh(record)
        return record

    @staticmethod
    def get_table_metadata(
        db: Session,
        user_id: int,
        data_source_id: int,
        table_name: str,
    ) -> Dict[str, Any]:
        """获取单表的用户自定义注释。"""
        Text2SQLService.get_data_source(db, data_source_id, user_id)
        records = db.query(TableMetadata).filter(
            TableMetadata.user_id == user_id,
            TableMetadata.data_source_id == data_source_id,
            TableMetadata.table_name == table_name,
        ).all()
        columns = {}
        table_comment = ""
        for record in records:
            if record.column_name:
                columns[record.column_name] = record.comment or ""
            else:
                table_comment = record.comment or ""
        return {
            "table_name": table_name,
            "table_comment": table_comment,
            "columns": columns,
        }

    @staticmethod
    def _get_comment_map(db: Session, user_id: int, data_source_id: int) -> Dict[str, str]:
        """获取注释映射 key=table.column 或 key=table."""
        records = db.query(TableMetadata).filter(
            TableMetadata.user_id == user_id,
            TableMetadata.data_source_id == data_source_id,
        ).all()
        result = {}
        for r in records:
            key = f"{r.table_name}.{r.column_name or ''}"
            if r.comment:
                result[key] = r.comment
        return result

    @staticmethod
    def test_connection(
        db: Session,
        user_id: int,
        data_source_id: int,
    ) -> Dict[str, Any]:
        """测试数据源连接"""
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)
        engine = Text2SQLEngine()
        return engine.test_connection(
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            schema=ds.schema_name,
        )

    @staticmethod
    def query(
        db: Session,
        user_id: int,
        data_source_id: int,
        natural_language: str,
        llm_config: Optional[dict] = None,
        include_summary: bool = False,
    ) -> Dict[str, Any]:
        """
        执行 text2SQL 查询
        """
        ds = Text2SQLService.get_data_source(db, data_source_id, user_id)

        # 构建 LLM 配置
        provider = "openai"
        model = "gpt-4o"
        api_key = None
        base_url = None
        timeout = 180
        if llm_config:
            provider = llm_config.get("provider", "openai")
            model = llm_config.get("model_name", "gpt-4o")
            api_key = llm_config.get("api_key")
            base_url = llm_config.get("base_url")
            timeout = max(int(llm_config.get("timeout") or 180), 180)

        engine = Text2SQLEngine(
            llm_provider=provider,
            llm_model=model,
            llm_api_key=api_key,
            llm_base_url=base_url,
            llm_timeout=timeout,
        )

        # 执行完整流程
        started_at = time.perf_counter()
        schema_info = Text2SQLService._get_cached_schema(db, engine, ds, user_id)
        result = engine.run(
            natural_language=natural_language,
            db_type=ds.db_type,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            password=ds.password,
            database=ds.database,
            schema=ds.schema_name,
            schema_info=schema_info,
            include_summary=include_summary,
        )
        execution_time_ms = int((time.perf_counter() - started_at) * 1000)

        # 保存查询历史（先将结果中的日期对象序列化为字符串）
        full_result_serialized = json.loads(
            json.dumps(result["result"], ensure_ascii=False, default=str)
        )
        query_record = Text2SQLQuery(
            user_id=user_id,
            data_source_id=data_source_id,
            natural_language=natural_language,
            generated_sql=result["sql"],
            executed_sql=result.get("result", {}).get("executed_sql") or result["sql"],
            schema_context=result.get("schema_info"),
            result_summary=json.dumps(result["result"], ensure_ascii=False, default=str)[:500],
            full_result=full_result_serialized,  # 完整结果（已序列化）
            llm_summary=result.get("summary", ""),  # LLM 分析
            status="success",
            execution_time_ms=execution_time_ms,
        )
        db.add(query_record)
        db.commit()
        db.refresh(query_record)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="data_source",
            resource_id=data_source_id,
            action="text2sql.query",
            metadata={
                "query_id": query_record.id,
                "row_count": result.get("result", {}).get("row_count"),
                "masked": result.get("result", {}).get("masked"),
                "execution_time_ms": execution_time_ms,
                "sql_guard": result.get("result", {}).get("sql_guard"),
            },
        )

        result["query_id"] = query_record.id
        result["execution_time_ms"] = execution_time_ms
        result["selection_trace"] = result.get("selection_trace", {})
        return result

    @staticmethod
    def analyze_query(
        db: Session,
        user_id: int,
        history_id: int,
        llm_config: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """Generate AI analysis for an existing query result on demand."""
        record = db.query(Text2SQLQuery).filter(
            Text2SQLQuery.id == history_id,
            Text2SQLQuery.user_id == user_id,
        ).first()
        if not record:
            raise NotFoundException("查询记录不存在")
        if record.llm_summary:
            return {"summary": record.llm_summary, "history_id": record.id}
        if not record.full_result:
            raise BizException("当前查询没有可分析的数据结果")

        provider = "openai"
        model = "gpt-4o"
        api_key = None
        base_url = None
        timeout = 180
        if llm_config:
            provider = llm_config.get("provider", "openai")
            model = llm_config.get("model_name", "gpt-4o")
            api_key = llm_config.get("api_key")
            base_url = llm_config.get("base_url")
            timeout = max(int(llm_config.get("timeout") or 180), 180)

        engine = Text2SQLEngine(
            llm_provider=provider,
            llm_model=model,
            llm_api_key=api_key,
            llm_base_url=base_url,
            llm_timeout=timeout,
        )
        started_at = time.perf_counter()
        summary = engine.summarize_result(record.natural_language, record.full_result) or "当前结果已查询完成，暂无更多可提炼的分析。"
        record.llm_summary = summary
        db.commit()
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="text2sql_query",
            resource_id=history_id,
            action="text2sql.analyze",
            metadata={"elapsed_ms": int((time.perf_counter() - started_at) * 1000)},
        )
        return {"summary": summary, "history_id": record.id}

    @staticmethod
    def list_query_history(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """查询历史列表"""
        query = db.query(Text2SQLQuery).filter(Text2SQLQuery.user_id == user_id)
        total = query.count()
        items = query.order_by(Text2SQLQuery.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

        def _parse_result(rs):
            if not rs:
                return []
            # full_result 是 JSON 类型，读取出来已经是 dict/list
            if isinstance(rs, dict) and "columns" in rs and "rows" in rs:
                return rs
            if isinstance(rs, (list, dict)):
                return []
            try:
                data = json.loads(rs)
                if isinstance(data, dict) and "columns" in data and "rows" in data:
                    return data
                return []
            except Exception:
                return []

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": q.id,
                    "natural_language": q.natural_language,
                    "generated_sql": q.generated_sql,
                    "executed_sql": q.executed_sql,
                    "status": q.status,
                    "result": _parse_result(q.full_result or q.result_summary),
                    "summary": q.llm_summary or "",
                    "created_at": q.created_at.isoformat() if q.created_at else None,
                }
                for q in items
            ],
        }

    @staticmethod
    def delete_query_history(
        db: Session,
        user_id: int,
        history_id: int,
    ) -> None:
        """删除单条查询历史"""
        record = db.query(Text2SQLQuery).filter(
            Text2SQLQuery.id == history_id,
            Text2SQLQuery.user_id == user_id,
        ).first()
        if not record:
            raise NotFoundException("查询记录不存在")
        db.delete(record)
        db.commit()


import json
