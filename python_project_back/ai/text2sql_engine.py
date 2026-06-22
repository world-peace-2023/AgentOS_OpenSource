"""
text2SQL 引擎
支持 MySQL / PostgreSQL / DM(达梦) / SQLite / SQLServer / Oracle
通过自然语言生成 SQL，并自动校验和执行（只读查询）
"""
import json
import re
from typing import Dict, List, Optional, Any
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine

from core.exceptions import BizException
from ai.llm_factory import LLMFactory
from ai.sql_guard import SQLGuard, add_limit
import datetime


class Text2SQLEngine:
    """text2SQL 引擎"""

    # 危险SQL关键词黑名单（禁止写入操作）
    WRITE_KEYWORDS = [
        "insert", "update", "delete", "drop", "truncate", "create",
        "alter", "grant", "revoke", "merge", "replace", "exec",
        "sp_executesql", "xp_cmdshell", "into outfile", "into dumpfile",
    ]
    SENSITIVE_FIELD_PATTERNS = (
        "phone", "mobile", "tel", "email", "id_card", "identity",
        "身份证", "手机号", "电话", "邮箱", "密码", "password", "secret",
    )
    SYSTEM_TABLE_NAMES = {
        "users", "files", "knowledge_bases", "document_chunks", "conversations",
        "messages", "tasks", "task_records", "upload_tasks", "workflow_executions", "audit_logs",
        "feedback", "llm_configs", "data_sources", "table_metadata",
        "text2sql_queries",
        "wiki_categories", "wiki_entries", "wiki_entry_versions", "wiki_entry_chunks",
        "resource_permissions", "user_menu_permissions", "mcp_servers",
    }
    SYSTEM_TABLE_PREFIXES = ("alembic_", "sqlite_", "pg_", "sys_", "information_schema")

    def __init__(
        self,
        llm_provider: str = "openai",
        llm_model: str = "gpt-4o",
        llm_api_key: Optional[str] = None,
        llm_base_url: Optional[str] = None,
        llm_timeout: int = 180,
    ):
        self.llm_client = LLMFactory.create_client(
            provider=llm_provider,
            api_key=llm_api_key,
            base_url=llm_base_url,
            timeout=llm_timeout,
        )
        self.llm_model = llm_model

    def _build_db_url(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
    ) -> str:
        """构建数据库连接URL"""
        pwd = quote_plus(password)
        db_type = db_type.lower()

        if db_type == "mysql":
            return f"mysql+pymysql://{username}:{pwd}@{host}:{port}/{database}"
        elif db_type in ("postgresql", "pg"):
            return f"postgresql+psycopg2://{username}:{pwd}@{host}:{port}/{database}"
        elif db_type == "dm":
            # 达梦数据库
            return f"dm+dmPython://{username}:{pwd}@{host}:{port}/{database}"
        elif db_type == "sqlite":
            return f"sqlite:///{database}"
        elif db_type in ("mssql", "sqlserver"):
            return f"mssql+pymssql://{username}:{pwd}@{host}:{port}/{database}"
        elif db_type == "oracle":
            return f"oracle+cx_oracle://{username}:{pwd}@{host}:{port}/{database}"
        else:
            raise BizException(f"不支持的数据库类型: {db_type}")

    def _create_engine(self, db_url: str, db_type: str = "") -> Engine:
        """创建数据库引擎（只读连接）"""
        db_type = (db_type or "").lower()
        connect_args = {"connect_timeout": 10}
        if db_type == "mysql":
            # PyMySQL may try to load the Windows certificate store even for local MySQL.
            # Disabling SSL avoids local certificate-store failures while keeping LAN/local dev stable.
            connect_args["ssl_disabled"] = True
        return create_engine(db_url, pool_pre_ping=True, connect_args=connect_args)

    def test_connection(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        测试数据库连接是否可用
        :return: {"success": bool, "message": str}
        """
        try:
            db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
            engine = self._create_engine(db_url, db_type)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return {"success": True, "message": "连接成功"}
        except Exception as e:
            print(f"[Text2SQL connection test failed] {e}", flush=True)
            return {
                "success": False,
                "message": "数据库连接失败，请检查数据库服务是否启动，以及主机、端口、账号和密码是否正确",
            }

    def get_schema_info(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        获取数据库Schema信息（表结构、字段类型等）
        """
        try:
            db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
            engine = self._create_engine(db_url, db_type)
            inspector = inspect(engine)

            schema_info = {
                "database": database,
                "db_type": db_type,
                "tables": [],
            }

            # 获取所有表
            if db_type in ("postgresql", "pg") and schema:
                table_names = inspector.get_table_names(schema=schema)
            else:
                table_names = inspector.get_table_names()

            for table_name in table_names[:20]:  # 限制表数量，避免Prompt过长
                # 关键：MySQL不传schema，PG才传
                if db_type in ("postgresql", "pg") and schema:
                    columns = inspector.get_columns(table_name, schema=schema)
                    pk = inspector.get_pk_constraint(table_name, schema=schema)
                else:
                    # MySQL、SQLite等直接调用，不带schema参数
                    columns = inspector.get_columns(table_name)
                    pk = inspector.get_pk_constraint(table_name)
                col_info = [
                    {
                        "name": col["name"],
                        "type": str(col["type"]),
                        "nullable": col.get("nullable", True),
                        "default": str(col.get("default", "")),
                    }
                    for col in columns
                ]

                # 获取主键
                pk_cols = pk.get("constrained_columns", []) if pk else []

                schema_info["tables"].append({
                    "name": table_name,
                    "columns": col_info,
                    "primary_keys": pk_cols,
                })

            return schema_info
        except Exception as e:
            raise BizException(f"获取数据库Schema失败: {e}")

    def list_tables(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
    ) -> List[str]:
        """获取数据源下的所有表名列表"""
        db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
        engine = self._create_engine(db_url, db_type)
        inspector = inspect(engine)
        if db_type in ("postgresql", "pg") and schema:
            return inspector.get_table_names(schema=schema)
        return inspector.get_table_names()

    def get_table_columns(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        table_name: str,
        schema: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """获取指定表的字段详情（含原生 comment）"""
        db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
        engine = self._create_engine(db_url, db_type)
        inspector = inspect(engine)

        if db_type in ("postgresql", "pg") and schema:
            columns = inspector.get_columns(table_name, schema=schema)
            pk = inspector.get_pk_constraint(table_name, schema=schema)
        else:
            columns = inspector.get_columns(table_name)
            pk = inspector.get_pk_constraint(table_name)

        pk_cols = pk.get("constrained_columns", []) if pk else []

        result = []
        for col in columns:
            result.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "default": str(col.get("default", "")) if col.get("default") is not None else None,
                "native_comment": col.get("comment", ""),  # 原生注释
                "is_primary_key": col["name"] in pk_cols,
            })
        return result

    @staticmethod
    def _quote_identifier(name: str, db_type: str) -> str:
        """根据不同数据库类型对标识符加引号，防止SQL注入和关键字冲突"""
        # 先清理输入，只允许字母数字下划线点（保留点用于schema.table）
        safe = "".join(c for c in name if c.isalnum() or c in "_$")
        if not safe:
            safe = name
        db = db_type.lower()
        if db in ("mysql",):
            return f"`{safe}`"
        elif db in ("mssql", "sqlserver"):
            return f"[{safe}]"
        else:
            # postgresql, sqlite, oracle, dm 等使用双引号
            return f'"{safe}"'

    def get_table_data(
        self,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        table_name: str,
        schema: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """分页查询表数据（只读）"""
        db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
        engine = self._create_engine(db_url, db_type)

        with engine.connect() as conn:
            safe_table = self._quote_identifier(table_name, db_type)
            if schema:
                safe_schema = self._quote_identifier(schema, db_type)
                full_table = f"{safe_schema}.{safe_table}"
            else:
                full_table = safe_table

            # 获取总条数
            count_sql = f"SELECT COUNT(*) FROM {full_table}"
            total = conn.execute(text(count_sql)).scalar()

            offset = (page - 1) * page_size

            # 分页查询
            if db_type in ("mysql", "postgresql", "pg", "sqlite", "dm"):
                query_sql = f"SELECT * FROM {full_table} LIMIT {page_size} OFFSET {offset}"
            elif db_type in ("mssql", "sqlserver"):
                query_sql = f"SELECT TOP {page_size} * FROM {full_table} ORDER BY (SELECT NULL)"
            else:
                query_sql = f"SELECT * FROM {full_table}"

            result = conn.execute(text(query_sql))
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

            return {
                "columns": columns,
                "rows": rows,
                "total": total,
                "page": page,
                "page_size": page_size,
            }

    def _build_prompt(
        self,
        natural_language: str,
        schema_info: Dict[str, Any],
        db_type: str,
    ) -> List[Dict[str, str]]:
        """构建 text2SQL 的 Prompt"""
        schema_text = json.dumps(
            self._compact_schema_for_prompt(natural_language, schema_info),
            ensure_ascii=False,
            separators=(",", ":"),
        )

        system_prompt = (
            f"你是一个专业的数据库查询助手。根据提供的数据库Schema和用户问题，"
            f"生成{db_type}数据库的SQL查询语句。\n"
            f"规则:\n"
            f"1. 只生成 SELECT 查询语句，禁止任何写入操作\n"
            f"2. SQL 必须准确反映用户的查询意图\n"
            f"3. 字段名和表名必须与Schema中完全一致\n"
            f"4. 如果用户问题模糊，尽量返回最可能的结果\n"
            f"5. 输出格式: 只输出SQL语句，不要任何解释"
        )

        user_prompt = f"数据库Schema:\n{schema_text}\n\n用户问题: {natural_language}\n\n请生成SQL:"

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    @staticmethod
    def _query_terms(text: str) -> List[str]:
        text = (text or "").lower()
        terms = [term for term in re.split(r"[\s,，。；;:：、]+", text) if term]
        alias_map = {
            "商品": ["good", "goods", "product", "item", "sku"],
            "产品": ["product", "good", "goods", "item", "sku"],
            "订单": ["order", "orders"],
            "客户": ["customer", "client", "user"],
            "用户": ["user", "member", "customer"],
            "价格": ["price", "amount", "money"],
            "数量": ["count", "qty", "quantity", "num", "number"],
            "名称": ["name", "title"],
            "键盘": ["keyboard", "key", "good", "goods", "product", "name"],
        }
        for zh, aliases in alias_map.items():
            if zh in text:
                terms.extend(aliases)
        return list(dict.fromkeys(terms))

    @classmethod
    def _score_table_by_name(cls, natural_language: str, table: Dict[str, Any]) -> int:
        terms = cls._query_terms(natural_language)
        table_name = str(table.get("name", "")).lower()
        table_comment = str(table.get("user_comment", "")).lower()
        score = 0
        for term in terms:
            if term and term in table_name:
                score += 4
            if term and term in table_comment:
                score += 6
        for zh in ("商品", "产品", "订单", "客户", "用户", "价格", "数量", "任务", "日志", "记录"):
            if zh in natural_language and zh in str(table.get("name", "")):
                score += 10
            if zh in natural_language and zh in str(table.get("user_comment", "")):
                score += 12
        return score

    @classmethod
    def _score_column_for_question(cls, natural_language: str, column: Dict[str, Any], table: Dict[str, Any]) -> int:
        terms = cls._query_terms(natural_language)
        column_name = str(column.get("name", "")).lower()
        column_comment = str(column.get("user_comment", "")).lower()
        table_comment = str(table.get("user_comment", "")).lower()
        score = 0
        for term in terms:
            if term and term in column_name:
                score += 5
            if term and term in column_comment:
                score += 6
            if term and term in table_comment:
                score += 2
        for zh in ("商品", "产品", "订单", "客户", "用户", "价格", "数量", "金额", "名称", "状态", "时间"):
            if zh in natural_language and zh in str(column.get("name", "")):
                score += 10
            if zh in natural_language and zh in str(column.get("user_comment", "")):
                score += 12
        if column.get("name") in (table.get("primary_keys") or []):
            score += 1
        return score

    @classmethod
    def _select_candidate_tables(cls, natural_language: str, schema_info: Dict[str, Any]) -> List[Dict[str, Any]]:
        tables = [
            table
            for table in (schema_info.get("tables", []) if isinstance(schema_info, dict) else [])
            if not cls._is_system_table(str(table.get("name", "")))
        ]
        ranked = sorted(
            ((table, cls._score_table_by_name(natural_language, table)) for table in tables),
            key=lambda item: item[1],
            reverse=True,
        )
        positive = [table for table, score in ranked if score > 0]
        return positive[:6] if positive else [table for table, _ in ranked[:3]]

    @classmethod
    def _prioritize_columns_for_table(
        cls,
        natural_language: str,
        table: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        columns = list(table.get("columns") or [])
        ranked = sorted(
            ((col, cls._score_column_for_question(natural_language, col, table)) for col in columns),
            key=lambda item: item[1],
            reverse=True,
        )
        positive = [col for col, score in ranked if score > 0]
        return positive if positive else columns

    @classmethod
    def explain_selection(cls, natural_language: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        candidate_tables = cls._select_candidate_tables(natural_language, schema_info)
        table_details = []
        for table in candidate_tables:
            ranked_columns = cls._prioritize_columns_for_table(natural_language, table)
            table_details.append({
                "table_name": table.get("name"),
                "table_comment": table.get("user_comment") or "",
                "table_score": cls._score_table_by_name(natural_language, table),
                "columns": [
                    {
                        "name": col.get("name"),
                        "comment": col.get("user_comment") or col.get("native_comment") or "",
                        "score": cls._score_column_for_question(natural_language, col, table),
                    }
                    for col in ranked_columns[:8]
                ],
            })
        return {
            "candidate_tables": table_details,
            "candidate_table_names": [item["table_name"] for item in table_details if item.get("table_name")],
        }

    @classmethod
    def _compact_schema_for_prompt(cls, natural_language: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        selected = cls._select_candidate_tables(natural_language, schema_info)
        compact_tables = []
        for table in selected:
            compact_columns = []
            for col in cls._prioritize_columns_for_table(natural_language, table)[:24]:
                compact_columns.append({
                    "name": col.get("name"),
                    "type": col.get("type"),
                    "comment": col.get("user_comment") or col.get("native_comment") or "",
                    "pk": col.get("name") in (table.get("primary_keys") or []),
                })
            compact_tables.append({
                "name": table.get("name"),
                "comment": table.get("user_comment") or "",
                "columns": compact_columns,
                "primary_keys": table.get("primary_keys") or [],
            })
        return {
            "database": schema_info.get("database"),
            "db_type": schema_info.get("db_type"),
            "tables": compact_tables,
        }

    @classmethod
    def _is_system_table(cls, table_name: str) -> bool:
        lowered = (table_name or "").lower()
        return lowered in cls.SYSTEM_TABLE_NAMES or lowered.startswith(cls.SYSTEM_TABLE_PREFIXES)

    @classmethod
    def _extract_sql_table_names(cls, sql: str) -> List[str]:
        cleaned = cls._strip_sql_comments(sql or "")
        table_names: List[str] = []
        for match in re.finditer(r"\b(?:from|join)\s+([`\"[\]\w.]+)", cleaned, flags=re.I):
            raw_name = match.group(1).strip().strip("`\"[]")
            if not raw_name:
                continue
            table_names.append(raw_name.split(".")[-1].strip("`\"[]"))
        return list(dict.fromkeys(name.lower() for name in table_names if name))

    @classmethod
    def _validate_sql_matches_question(cls, natural_language: str, sql: str, schema_info: Optional[Dict[str, Any]] = None) -> None:
        text = natural_language or ""
        used_tables = cls._extract_sql_table_names(sql)
        compact_schema = cls._compact_schema_for_prompt(natural_language, schema_info or {})
        allowed_tables = {
            str(table.get("name", "")).lower()
            for table in (compact_schema.get("tables", []) or [])
            if table.get("name")
        }
        system_hits = [table for table in used_tables if cls._is_system_table(table)]
        disallowed_hits = [
            table
            for table in used_tables
            if table not in allowed_tables and not cls._is_system_table(table)
        ]
        if system_hits:
            raise BizException(
                "生成的 SQL 命中了系统内部表，和当前业务问题不匹配。请先在“数据字典”中给业务表和字段补充注释后重试。"
            )
        if disallowed_hits:
            raise BizException(
                "生成的 SQL 使用了未选中的表，说明当前问题和表注释还没有对齐。请先补充表说明，再重新提问。"
            )

    @classmethod
    def _try_rule_based_sql(cls, natural_language: str, schema_info: Dict[str, Any], db_type: str) -> Optional[str]:
        text = natural_language or ""
        if not any(keyword in text for keyword in ("商品", "产品", "货品")):
            return None
        value = ""
        for marker in ("包含", "含有", "带有", "有关", "相关", "关键字", "关键词", "名称为", "名字为"):
            if marker in text:
                value = text.split(marker, 1)[1]
                break
        value = value.lstrip("于为是有")
        value = re.split(r"(?:的|都|并|且|，|,|。|；|;|展示|显示|列出|查出|查询|出来)", value, maxsplit=1)[0].strip()
        if not value:
            return None
        tables = cls._select_candidate_tables(natural_language, schema_info)
        preferred_columns = ("good_name", "goods_name", "product_name", "item_name", "sku_name", "name", "title")
        for table in tables:
            table_name = table.get("name")
            if cls._is_system_table(str(table_name)):
                continue
            column_names = [str(col.get("name", "")) for col in cls._prioritize_columns_for_table(natural_language, table)]
            target_column = next((col for col in preferred_columns if col in column_names), None)
            if not target_column:
                target_column = next((col for col in column_names if "name" in col.lower()), None)
            if target_column and table_name:
                quote = "`" if (db_type or "").lower() == "mysql" else '"'
                safe_value = value.replace("'", "''")
                return f"SELECT * FROM {quote}{table_name}{quote} WHERE {quote}{target_column}{quote} LIKE '%{safe_value}%'"
        return None

    @staticmethod
    def _strip_sql_comments(sql: str) -> str:
        sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
        sql = re.sub(r"--.*?$", " ", sql, flags=re.M)
        return sql.strip()

    def validate_sql(self, sql: str) -> bool:
        """
        校验SQL是否安全（只读查询）
        :return: True 表示安全，False 表示危险
        """
        return SQLGuard.validate(sql).allowed

    def validate_sql_detail(self, sql: str) -> Dict[str, Any]:
        """返回 SQL 安全校验详情，便于审计和前端展示友好信息。"""
        result = SQLGuard.validate(sql)
        return {
            "allowed": result.allowed,
            "normalized_sql": result.normalized_sql,
            "reasons": result.reasons,
            "risk_level": result.risk_level,
        }

    @staticmethod
    def _mask_value(value: Any) -> Any:
        if value is None:
            return value
        text_value = str(value)
        if re.fullmatch(r"1[3-9]\d{9}", text_value):
            return f"{text_value[:3]}****{text_value[-4:]}"
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text_value):
            name, domain = text_value.split("@", 1)
            return f"{name[:2]}***@{domain}"
        if re.fullmatch(r"\d{15}|\d{17}[\dXx]", text_value):
            return f"{text_value[:4]}********{text_value[-4:]}"
        return value

    def mask_sensitive_result(self, query_result: Dict[str, Any]) -> Dict[str, Any]:
        columns = query_result.get("columns", [])
        rows = query_result.get("rows", [])
        sensitive_indexes = [
            idx for idx, col in enumerate(columns)
            if any(pattern in str(col).lower() for pattern in self.SENSITIVE_FIELD_PATTERNS)
        ]
        if not sensitive_indexes:
            # Even if column names are safe, mask obvious values.
            masked_rows = [[self._mask_value(value) for value in row] for row in rows]
        else:
            masked_rows = []
            for row in rows:
                masked_rows.append([
                    self._mask_value(value) if idx in sensitive_indexes else self._mask_value(value)
                    for idx, value in enumerate(row)
                ])

        return {
            **query_result,
            "rows": masked_rows,
            "masked": bool(sensitive_indexes),
        }

    def generate_sql(
        self,
        natural_language: str,
        schema_info: Dict[str, Any],
        db_type: str,
    ) -> str:
        """
        生成SQL语句
        """
        messages = self._build_prompt(natural_language, schema_info, db_type)

        response = LLMFactory.chat(
            self.llm_client,
            model=self.llm_model,
            messages=messages,
            temperature=0.1,  # 低温度，保证确定性
            max_tokens=2048,
        )

        sql = response.choices[0].message.content.strip()

        # 清理代码块标记
        sql = re.sub(r"```sql?\s*", "", sql)
        sql = re.sub(r"```\s*", "", sql)
        sql = sql.strip()

        return sql

    def execute_query(
        self,
        sql: str,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        执行SQL查询（只读）
        :return: {"columns": List[str], "rows": List[List], "row_count": int}
        """
        guard_result = SQLGuard.validate(sql)
        if not guard_result.allowed:
            raise BizException("SQL 语句未通过安全校验，仅允许只读查询")

        try:
            db_url = self._build_db_url(db_type, host, port, username, password, database, schema)
            engine = self._create_engine(db_url, db_type)

            with engine.connect() as conn:
                executed_sql = add_limit(guard_result.normalized_sql, db_type, limit)

                result = conn.execute(text(executed_sql))
                columns = list(result.keys())
                rows = [list(row) for row in result.fetchall()]

                return self.mask_sensitive_result({
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "executed_sql": executed_sql,
                    "sql_guard": {
                        "allowed": guard_result.allowed,
                        "risk_level": guard_result.risk_level,
                        "reasons": guard_result.reasons,
                    },
                })
        except Exception as e:
            raise BizException(f"SQL 执行失败: {e}")

    @staticmethod
    def json_serial(obj):
        if isinstance(obj, (datetime.datetime, datetime.date)):
            return obj.isoformat()
        raise TypeError(f"Type {type(obj)} not serializable")

    def summarize_result(
        self,
        natural_language: str,
        query_result: Dict[str, Any],
    ) -> str:
        """
        让 LLM 对查询结果做深入的总结分析
        返回结构化的分析文本，包含数据概览、关键发现、趋势判断等
        """
        # 限制结果大小，避免 Prompt 过长
        preview = {
            "columns": query_result.get("columns", []),
            "rows": query_result.get("rows", [])[:20],
            "row_count": query_result.get("row_count", 0),
        }
        result_text = json.dumps(preview, default=self.json_serial, ensure_ascii=False, indent=2)

        system_prompt = (
            "你是一位资深数据分析师，擅长从数据库查询结果中提炼有价值的信息。"
            "请根据用户的原始问题和查询结果数据，从以下维度进行深入分析并用中文输出：\n"
            "1. 数据概览：说明查询到了多少条数据，涉及哪些维度\n"
            "2. 关键发现：指出数据中最值得注意的特征、分布规律或异常点\n"
            "3. 趋势判断：如果数据包含时间或顺序信息，分析变化趋势\n"
            "4. 建议：基于数据给出简短的可操作建议\n"
            # "要求：每个维度用一句话概括，整体控制在200字以内，语言专业简洁。"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"用户问题: {natural_language}\n\n查询结果:\n{result_text}\n\n请进行数据分析:",
            },
        ]

        try:
            response = LLMFactory.chat(
                self.llm_client,
                model=self.llm_model,
                messages=messages,
                temperature=0.3,
                max_tokens=1024,
            )
            return response.choices[0].message.content.strip()
        except Exception:
            # LLM 总结失败不影响主流程
            return ""


    def run(
        self,
        natural_language: str,
        db_type: str,
        host: str,
        port: int,
        username: str,
        password: str,
        database: str,
        schema: Optional[str] = None,
        schema_info: Optional[Dict[str, Any]] = None,
        include_summary: bool = False,
    ) -> Dict[str, Any]:
        """
        完整的 text2SQL 流程
        :return: {
            "sql": 生成的SQL,
            "result": 查询结果,
            "summary": AI总结分析,
            "schema_info": Schema信息,
        }
        """
        # 1. 获取Schema
        schema_info = schema_info or self.get_schema_info(
            db_type, host, port, username, password, database, schema
        )
        selection_trace = self.explain_selection(natural_language, schema_info)

        # 2. 生成SQL
        sql = self._try_rule_based_sql(natural_language, schema_info, db_type) or self.generate_sql(natural_language, schema_info, db_type)
        self._validate_sql_matches_question(natural_language, sql, schema_info)

        # 3. 执行SQL
        result = self.execute_query(
            sql, db_type, host, port, username, password, database, schema
        )

        # 4. AI 总结分析
        summary = self.summarize_result(natural_language, result) if include_summary else ""

        return {
            "sql": sql,
            "result": result,
            "summary": summary,
            "schema_info": schema_info,
            "selection_trace": selection_trace,
        }
