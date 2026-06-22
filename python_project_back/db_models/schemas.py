"""
Pydantic 数据模型（请求 / 响应校验）
"""
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Any, Optional, Literal, List


# ====================== 基础响应 ======================

class BaseResponse(BaseModel):
    """统一响应基类"""
    model_config = ConfigDict(from_attributes=True)

    code: int = Field(default=200, description="业务状态码")
    msg: str = Field(default="操作成功", description="提示信息")
    data: Optional[Any] = Field(default=None, description="响应数据")


# ====================== 用户注册 ======================

class UserRegisterRequest(BaseModel):
    """用户注册请求"""
    username: str = Field(..., min_length=3, max_length=50, description="用户名")
    password: str = Field(..., min_length=6, max_length=128, description="密码")
    email: EmailStr = Field(..., description="邮箱")
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")


class UserRegisterResponse(BaseModel):
    """用户注册响应"""
    user_id: int = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")


# ====================== 用户登录 ======================

class UserLoginRequest(BaseModel):
    """用户登录请求：支持用户名/邮箱/手机号 + 密码"""
    username: str = Field(..., min_length=1, max_length=100, description="用户名/邮箱/手机号")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class UserLoginResponse(BaseModel):
    """用户登录响应"""
    access_token: str = Field(..., description="JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    user_id: int = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")
    email: Optional[str] = Field(default=None, description="邮箱")
    phone: Optional[str] = Field(default=None, description="手机号")


# ====================== 当前用户信息 ======================

class UserInfoResponse(BaseModel):
    """当前登录用户信息"""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")
    email: Optional[str] = Field(default=None, description="邮箱")
    phone: Optional[str] = Field(default=None, description="手机号")
    is_active: bool = Field(default=True, description="账号状态")
    created_at: Optional[str] = Field(default=None, description="创建时间")


class ChangePasswordRequest(BaseModel):
    """修改密码请求"""
    old_password: str = Field(..., min_length=1, max_length=128, description="原密码")
    new_password: str = Field(..., min_length=6, max_length=128, description="新密码")


# ====================== 知识库 ======================

class KnowledgeBaseCreateRequest(BaseModel):
    """创建知识库请求"""
    name: str = Field(..., min_length=1, max_length=100, description="知识库名称")
    description: Optional[str] = Field(default=None, max_length=500, description="描述")
    is_public: bool = Field(default=False, description="是否创建为公共知识库，仅管理员可创建")


class KnowledgeBaseResponse(BaseModel):
    """知识库响应"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str]
    user_id: int
    is_public: bool = False
    created_at: Optional[str]


# ====================== 文件上传 ======================

class FileUploadResponse(BaseModel):
    """文件上传响应"""
    file_id: int = Field(..., description="文件ID")
    file_name: str = Field(..., description="文件名")
    file_size: int = Field(..., description="文件大小(字节)")
    file_path: str = Field(..., description="存储路径")
    status: str = Field(default="uploaded", description="文件状态")


class FileListResponse(BaseModel):
    """文件列表响应"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    file_type: str
    file_size: int
    status: str
    created_at: Optional[str]


# ====================== 对话 ======================

class ChatRequest(BaseModel):
    """对话请求"""
    conversation_id: Optional[int] = Field(default=None, description="会话ID（为空则创建新会话）")
    kb_id: Optional[int] = Field(default=None, description="知识库ID")
    message: str = Field(..., min_length=1, max_length=8000, description="用户消息")


class AgentChatRequest(BaseModel):
    """统一 Agent 对话请求"""
    conversation_id: Optional[int] = Field(default=None, description="会话ID（为空则创建新会话）")
    message: str = Field(..., min_length=1, max_length=8000, description="用户消息")
    kb_id: Optional[int] = Field(default=None, description="知识库ID；传入后优先走 RAG")
    data_source_id: Optional[int] = Field(default=None, description="数据源ID；传入后优先走 Text2SQL")
    conversation_type: Literal["agent", "chat"] = Field(
        default="agent",
        description="会话所属入口：agent 工作台或普通 chat",
    )
    force_intent: Optional[Literal["rag", "text2sql", "wiki", "chat"]] = Field(
        default=None,
        description="强制指定意图；为空时由 Agent 路由器判断",
    )


class ChatMessageResponse(BaseModel):
    """对话消息响应"""
    role: str = Field(..., description="角色: user/assistant")
    content: str = Field(..., description="消息内容")
    used_tokens: int = Field(default=0, description="消耗Token数")
    created_at: Optional[str] = Field(default=None, description="发送时间")


class ChatStreamResponse(BaseModel):
    """流式对话响应（SSE）"""
    delta: str = Field(..., description="增量文本")
    done: bool = Field(default=False, description="是否结束")


class FeedbackCreateRequest(BaseModel):
    """回答反馈请求"""
    conversation_id: Optional[int] = Field(default=None, description="会话ID")
    message_id: Optional[int] = Field(default=None, description="消息ID")
    run_id: Optional[int] = Field(default=None, description="Agent运行ID")
    rating: Optional[int] = Field(default=None, ge=1, le=5, description="评分 1-5")
    correct_intent: Optional[str] = Field(default=None, max_length=50, description="正确意图")
    corrected_answer: Optional[str] = Field(default=None, max_length=8000, description="正确答案")
    reason: Optional[str] = Field(default=None, max_length=2000, description="错误原因或补充说明")


class WikiCategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="分类名称")
    description: Optional[str] = Field(default=None, max_length=500, description="分类描述")
    sort_order: int = Field(default=0, description="排序")


class WikiEntryCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="标题")
    summary: Optional[str] = Field(default=None, max_length=500, description="摘要")
    content: str = Field(..., min_length=1, max_length=50000, description="正文")
    category_id: Optional[int] = Field(default=None, description="分类ID")
    tags: List[str] = Field(default_factory=list, description="标签")
    status: Literal["draft", "published", "archived"] = Field(default="published", description="状态")


class WikiEntryUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200, description="标题")
    summary: Optional[str] = Field(default=None, max_length=500, description="摘要")
    content: Optional[str] = Field(default=None, min_length=1, max_length=50000, description="正文")
    category_id: Optional[int] = Field(default=None, description="分类ID")
    tags: Optional[List[str]] = Field(default=None, description="标签")
    status: Optional[Literal["draft", "published", "archived"]] = Field(default=None, description="状态")
