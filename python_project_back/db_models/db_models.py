"""
数据库 ORM 模型定义
所有模型继承自 Base，表结构由迁移工具或独立脚本创建
不要在模块导入时执行 create_all（避免启动延迟和意外建表）
"""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey, func, Float, Text, JSON
from sqlalchemy.orm import relationship, declarative_base

# 兼容 pgvector：如果未安装则使用占位
# 注：实际使用 VECTOR 类型前，需在 PostgreSQL 中执行：CREATE EXTENSION IF NOT EXISTS vector;
try:
    from pgvector.sqlalchemy import Vector
except ImportError:
    # 占位符，避免导入时报错
    class Vector:
        def __init__(self, dim: int | None = None):
            self.dim = dim

# ORM 基类
Base = declarative_base()


class User(Base):
    """用户表"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="用户ID")
    username = Column(String(50), unique=True, nullable=False, comment="用户名")
    phone = Column(String(20), unique=True, nullable=True, comment="手机号")
    email = Column(String(100), unique=True, nullable=True, comment="邮箱")
    hashed_password = Column(String(255), nullable=False, comment="加密后的密码")
    is_active = Column(Boolean, default=True, comment="账号是否启用")
    role = Column(String(20), default="user", nullable=False, comment="角色：admin/user")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    knowledge_bases = relationship("KnowledgeBase", back_populates="user", cascade="all, delete")
    files = relationship("File", back_populates="user")
    conversations = relationship("Conversation", back_populates="user")

    def to_dict(self) -> dict:
        """转换为字典（安全，不包含密码）"""
        return {
            "id": self.id,
            "username": self.username,
            "phone": self.phone,
            "email": self.email,
            "is_active": self.is_active,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class KnowledgeBase(Base):
    """知识库表"""

    __tablename__ = "knowledge_bases"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="知识库ID")
    name = Column(String(100), nullable=False, comment="知识库名称")
    description = Column(String, nullable=True, comment="知识库描述")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    is_public = Column(Boolean, default=False, nullable=False, comment="是否公共知识库")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")

    user = relationship("User", back_populates="knowledge_bases")
    files = relationship("File", back_populates="kb", cascade="all, delete")
    conversations = relationship("Conversation", back_populates="kb")


class File(Base):
    """文件表"""

    __tablename__ = "files"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="文件ID")
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False, comment="所属知识库ID")
    file_name = Column(String(255), nullable=False, comment="原始文件名")
    file_path = Column(String(512), nullable=False, comment="MinIO存储路径/访问地址")
    file_type = Column(String(50), nullable=False, comment="文件类型：pdf/txt/docx/md")
    file_size = Column(Integer, nullable=False, comment="文件大小（字节）")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="上传用户ID")
    status = Column(String(20), default="uploaded", comment="文件状态：uploaded/parsing/finished/failed")
    md_path = Column(String(512), nullable=True, comment="解析后的 Markdown 中间文件路径")
    error_msg = Column(Text, nullable=True, comment="文件处理失败原因")
    page_count = Column(Integer, nullable=True, comment="页数")
    chunk_count = Column(Integer, default=0, comment="切片数量")
    created_at = Column(TIMESTAMP, default=func.now(), comment="上传时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")

    kb = relationship("KnowledgeBase", back_populates="files")
    user = relationship("User", back_populates="files")
    chunks = relationship("DocumentChunk", back_populates="file", cascade="all, delete")


class DocumentChunk(Base):
    """文档切片向量表（RAG核心）"""

    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="切片ID")
    file_id = Column(Integer, ForeignKey("files.id", ondelete="CASCADE"), nullable=False, comment="所属文件ID")
    parent_chunk_id = Column(Integer, ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True, comment="父切片ID")
    content = Column(String, nullable=False, comment="文本片段内容")
    embedding = Column(Vector(), nullable=True, comment="向量，用于相似度检索")
    chunk_index = Column(Integer, nullable=False, comment="切片序号，记录拆分顺序")
    chunk_type = Column(String(20), default="child", comment="切片类型：parent/child")
    heading_path = Column(String(500), nullable=True, comment="Markdown 标题路径")
    token_count = Column(Integer, default=0, comment="近似 token 数")
    milvus_id = Column(String(100), nullable=True, comment="Milvus 向量ID")
    es_doc_id = Column(String(100), nullable=True, comment="Elasticsearch 文档ID")
    page_num = Column(Integer, nullable=True, comment="来源页码（前端展示用）")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")

    file = relationship("File", back_populates="chunks")


class Conversation(Base):
    """对话会话表"""

    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="会话ID")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="所属用户ID")
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="SET NULL"), nullable=True, comment="绑定的知识库ID（可为空）")
    conversation_type = Column(String(20), default="agent", nullable=False, comment="会话类型: chat/agent/rag")
    title = Column(String(255), nullable=True, comment="会话标题，自动生成或用户自定义")
    history_summary = Column(Text, nullable=True, comment="历史对话摘要缓存，用于超长上下文压缩")
    summary_updated_at = Column(TIMESTAMP, nullable=True, comment="摘要更新时间")
    created_at = Column(TIMESTAMP, default=func.now(), comment="会话创建时间")

    user = relationship("User", back_populates="conversations")
    kb = relationship("KnowledgeBase", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete")


class Message(Base):
    """对话消息表"""

    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="消息ID")
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, comment="所属会话ID")
    role = Column(String(20), nullable=False, comment="角色：user用户提问/assistantAI回复")
    content = Column(String, nullable=False, comment="消息文本内容")
    used_tokens = Column(Integer, default=0, comment="本次问答消耗的Token数量")
    created_at = Column(TIMESTAMP, default=func.now(), comment="消息发送时间")

    conversation = relationship("Conversation", back_populates="messages")


# ========================== 新增表 ==========================

class DataSource(Base):
    """外部数据源配置（text2SQL等场景使用）"""

    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="数据源ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    name = Column(String(100), nullable=False, comment="数据源名称")
    db_type = Column(String(20), nullable=False, comment="数据库类型: mysql/postgresql/dm/sqlite/mssql/oracle")
    host = Column(String(255), nullable=False, comment="主机地址")
    port = Column(Integer, nullable=False, comment="端口")
    username = Column(String(100), nullable=False, comment="用户名")
    password = Column(String(255), nullable=False, comment="密码(加密存储)")
    database = Column(String(100), nullable=False, comment="数据库名")
    schema_name = Column(String(100), nullable=True, comment="Schema名(PG/DM等)")
    description = Column(String(500), nullable=True, comment="描述")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class WikiCategory(Base):
    """Wiki 分类表，用于结构化管理高置信知识。"""

    __tablename__ = "wiki_categories"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="分类ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    name = Column(String(100), nullable=False, comment="分类名称")
    description = Column(String(500), nullable=True, comment="分类描述")
    sort_order = Column(Integer, default=0, comment="排序")
    is_deleted = Column(Boolean, default=False, comment="是否删除")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class WikiEntry(Base):
    """Wiki 条目表。"""

    __tablename__ = "wiki_entries"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="条目ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    category_id = Column(Integer, ForeignKey("wiki_categories.id", ondelete="SET NULL"), nullable=True, comment="分类ID")
    title = Column(String(200), nullable=False, comment="标题")
    summary = Column(String(500), nullable=True, comment="摘要")
    content = Column(Text, nullable=False, comment="正文")
    tags = Column(JSON, nullable=True, comment="标签列表")
    status = Column(String(20), default="published", comment="状态: draft/published/archived")
    is_deleted = Column(Boolean, default=False, comment="是否删除")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class WikiEntryChunk(Base):
    """Semantic search chunks generated from curated Wiki entries."""

    __tablename__ = "wiki_entry_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Wiki chunk ID")
    entry_id = Column(Integer, ForeignKey("wiki_entries.id", ondelete="CASCADE"), nullable=False, comment="Wiki entry ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="Owner user ID")
    content = Column(Text, nullable=False, comment="Chunk content")
    chunk_index = Column(Integer, nullable=False, comment="Chunk order")
    heading_path = Column(String(500), nullable=True, comment="Heading path")
    token_count = Column(Integer, default=0, comment="Approx token count")
    embedding = Column(Vector(), nullable=True, comment="Embedding vector")
    embedding_provider = Column(String(50), nullable=True, comment="Embedding provider")
    embedding_model = Column(String(100), nullable=True, comment="Embedding model")
    created_at = Column(TIMESTAMP, default=func.now(), comment="Created at")


class WikiEntryVersion(Base):
    """Wiki entry version snapshots for audit and rollback."""

    __tablename__ = "wiki_entry_versions"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="版本ID")
    entry_id = Column(Integer, ForeignKey("wiki_entries.id", ondelete="CASCADE"), nullable=False, comment="Wiki条目ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="操作用户ID")
    version_no = Column(Integer, nullable=False, comment="版本号")
    title = Column(String(200), nullable=False, comment="标题快照")
    summary = Column(String(500), nullable=True, comment="摘要快照")
    content = Column(Text, nullable=False, comment="正文快照")
    tags = Column(JSON, nullable=True, comment="标签快照")
    status = Column(String(20), nullable=False, comment="状态快照")
    change_note = Column(String(500), nullable=True, comment="变更说明")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")


class ResourcePermission(Base):
    """资源授权表：支持将知识库、数据源授权给其他用户读取。"""

    __tablename__ = "resource_permissions"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="授权ID")
    resource_type = Column(String(30), nullable=False, comment="资源类型: knowledge_base/data_source")
    resource_id = Column(Integer, nullable=False, comment="资源ID")
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="资源拥有者")
    grantee_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="被授权用户")
    permission = Column(String(20), default="read", nullable=False, comment="权限: read/write/admin")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class UserMenuPermission(Base):
    """用户菜单/功能权限表。"""

    __tablename__ = "user_menu_permissions"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="权限ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    permission_key = Column(String(50), nullable=False, comment="菜单/功能权限标识")
    is_enabled = Column(Boolean, default=True, nullable=False, comment="是否启用")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class LLMConfig(Base):
    """AI模型配置表（LLM / Embedding / Reranker）"""

    __tablename__ = "llm_configs"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="配置ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    config_type = Column(String(20), nullable=False, comment="类型: llm / embedding / reranker")
    provider = Column(String(50), nullable=False, comment="提供商: openai / azure / ollama / vllm / local")
    model_name = Column(String(100), nullable=False, comment="模型名称")
    api_key = Column(String(255), nullable=True, comment="API密钥(加密存储)")
    base_url = Column(String(255), nullable=True, comment="自定义Base URL")
    max_tokens = Column(Integer, default=4096, comment="最大Token数")
    temperature = Column(Float, default=0.7, comment="温度参数")
    timeout = Column(Integer, default=60, comment="超时时间(秒)")
    extra_params = Column(JSON, nullable=True, comment="额外参数JSON")
    is_default = Column(Boolean, default=False, comment="是否为默认配置")
    is_active = Column(Boolean, default=True, comment="是否启用")
    is_deleted = Column(Boolean, default=False, comment="是否删除")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class MCPServer(Base):
    """MCP服务器配置表"""

    __tablename__ = "mcp_servers"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="配置ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    name = Column(String(100), nullable=False, comment="服务器名称")
    server_type = Column(String(20), nullable=False, comment="类型: sse / stdio")
    endpoint = Column(String(255), nullable=False, comment="SSE端点URL或命令路径")
    transport_config = Column(JSON, nullable=True, comment="传输层配置JSON")
    tools_enabled = Column(JSON, nullable=True, comment="启用的工具列表")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class Text2SQLQuery(Base):
    """text2SQL查询历史表"""

    __tablename__ = "text2sql_queries"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="查询ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, comment="数据源ID")
    natural_language = Column(Text, nullable=False, comment="自然语言问题")
    generated_sql = Column(Text, nullable=True, comment="生成的SQL")
    executed_sql = Column(Text, nullable=True, comment="实际执行的SQL(脱敏后)")
    schema_context = Column(JSON, nullable=True, comment="数据库Schema上下文")
    result_summary = Column(Text, nullable=True, comment="查询结果摘要")
    full_result = Column(JSON, nullable=True, comment="完整查询结果(columns+rows)")
    llm_summary = Column(Text, nullable=True, comment="LLM分析总结")
    status = Column(String(20), default="success", comment="状态: success / failed / review")
    error_msg = Column(Text, nullable=True, comment="错误信息")
    execution_time_ms = Column(Integer, nullable=True, comment="执行耗时(ms)")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")


class UploadTask(Base):
    """文件上传任务表"""

    __tablename__ = "upload_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="任务ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=True, comment="关联知识库ID")
    total_files = Column(Integer, default=0, comment="总文件数")
    processed_files = Column(Integer, default=0, comment="已处理数")
    failed_files = Column(Integer, default=0, comment="失败数")
    status = Column(String(20), default="pending", comment="状态: pending / processing / completed / failed")
    error_summary = Column(Text, nullable=True, comment="错误摘要")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class TaskRecord(Base):
    """通用任务记录表，用于追踪文件管道、重试和失败原因"""

    __tablename__ = "task_records"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="任务ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    task_type = Column(String(50), nullable=False, comment="任务类型：document_pipeline 等")
    resource_type = Column(String(50), nullable=True, comment="资源类型：file/kb 等")
    resource_id = Column(Integer, nullable=True, comment="资源ID")
    file_id = Column(Integer, ForeignKey("files.id", ondelete="CASCADE"), nullable=True, comment="关联文件ID")
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=True, comment="关联知识库ID")
    stage = Column(String(30), default="pending", comment="当前阶段：pending/parsing/chunking/embedding/indexing")
    status = Column(String(20), default="pending", comment="状态：pending/running/success/failed")
    progress = Column(Integer, default=0, comment="进度百分比")
    payload = Column(JSON, nullable=True, comment="任务输入")
    result = Column(JSON, nullable=True, comment="任务输出")
    error_msg = Column(Text, nullable=True, comment="失败原因")
    retry_count = Column(Integer, default=0, comment="已重试次数")
    max_retries = Column(Integer, default=3, comment="最大重试次数")
    started_at = Column(TIMESTAMP, nullable=True, comment="开始时间")
    finished_at = Column(TIMESTAMP, nullable=True, comment="结束时间")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class AuditLog(Base):
    """关键操作审计日志"""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="审计ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="用户ID")
    organization_id = Column(Integer, nullable=True, comment="组织ID")
    resource_type = Column(String(50), nullable=False, comment="资源类型")
    resource_id = Column(String(100), nullable=True, comment="资源ID")
    action = Column(String(80), nullable=False, comment="操作")
    request_id = Column(String(100), nullable=True, comment="请求ID")
    ip = Column(String(80), nullable=True, comment="IP")
    user_agent = Column(String(500), nullable=True, comment="User-Agent")
    audit_metadata = Column(JSON, nullable=True, comment="审计元数据")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")


class Feedback(Base):
    """回答质量反馈"""

    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="反馈ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=True, comment="会话ID")
    message_id = Column(Integer, ForeignKey("messages.id", ondelete="SET NULL"), nullable=True, comment="消息ID")
    run_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True, comment="运行ID")
    rating = Column(Integer, nullable=True, comment="评分：1-5")
    correct_intent = Column(String(50), nullable=True, comment="用户标注的正确意图")
    corrected_answer = Column(Text, nullable=True, comment="用户给出的正确答案")
    reason = Column(Text, nullable=True, comment="错误原因或补充说明")
    feedback_metadata = Column(JSON, nullable=True, comment="扩展元数据")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")


class WorkflowExecution(Base):
    """LangGraph工作流执行记录表"""

    __tablename__ = "workflow_executions"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="执行ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, comment="关联对话ID")
    workflow_type = Column(String(50), nullable=False, comment="类型: rag / text2sql / mcp")
    graph_state = Column(JSON, nullable=True, comment="LangGraph执行状态快照")
    node_executions = Column(JSON, nullable=True, comment="各节点执行结果")
    final_output = Column(Text, nullable=True, comment="最终输出")
    execution_time_ms = Column(Integer, nullable=True, comment="总耗时(ms)")
    status = Column(String(20), default="running", comment="状态: running / completed / failed")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")


class TableMetadata(Base):
    """数据字典/表字段注释表（用户自定义，用于提升Text2SQL准确性）"""

    __tablename__ = "table_metadata"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="ID")
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="所属用户ID")
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, comment="数据源ID")
    table_name = Column(String(255), nullable=False, comment="表名")
    column_name = Column(String(255), nullable=True, comment="字段名（NULL表示表级注释）")
    comment = Column(Text, nullable=True, comment="用户自定义注释")
    created_at = Column(TIMESTAMP, default=func.now(), comment="创建时间")
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now(), comment="更新时间")

    __table_args__ = (
        # 同一用户同一数据源下，表+字段唯一
        {"mysql_charset": "utf8mb4"},
    )
