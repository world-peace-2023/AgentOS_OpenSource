"""
通用工具函数
"""
import uuid
import re
from datetime import datetime, timezone


def generate_uuid() -> str:
    """生成标准 UUID 字符串"""
    return str(uuid.uuid4())


def generate_short_id(length: int = 12) -> str:
    """生成短 ID（URL 友好）"""
    return uuid.uuid4().hex[:length]


def utc_now() -> datetime:
    """获取当前 UTC 时间"""
    return datetime.now(timezone.utc)


def format_datetime(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """格式化日期时间为字符串"""
    if dt is None:
        return ""
    return dt.strftime(fmt)


def is_valid_phone(phone: str) -> bool:
    """校验中国大陆手机号格式"""
    pattern = r"^1[3-9]\d{9}$"
    return bool(re.match(pattern, phone))


def is_valid_email(email: str) -> bool:
    """校验邮箱格式"""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def mask_phone(phone: str) -> str:
    """手机号脱敏：138****8888"""
    if len(phone) == 11:
        return phone[:3] + "****" + phone[7:]
    return phone


def mask_email(email: str) -> str:
    """邮箱脱敏：a***@example.com"""
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return f"*@{domain}"
    masked_local = local[0] + "***"
    return f"{masked_local}@{domain}"


def to_camel_case(snake_str: str) -> str:
    """下划线转驼峰：hello_world -> helloWorld"""
    components = snake_str.split("_")
    return components[0] + "".join(x.capitalize() for x in components[1:])


def to_snake_case(camel_str: str) -> str:
    """驼峰转下划线：helloWorld -> hello_world"""
    import re
    s1 = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", camel_str)
    return re.sub("([a-z0-9])([A-Z])", r"\1_\2", s1).lower()
