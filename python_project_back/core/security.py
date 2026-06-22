"""
安全模块：密码哈希、JWT Token 生成与校验
"""
from datetime import datetime, timedelta, timezone
from typing import Union
from passlib.context import CryptContext
from jose import jwt, JWTError

from core.settings import settings
from core.exceptions import AuthException

# 密码加密上下文：使用 bcrypt 算法
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    校验明文密码与哈希密码是否匹配
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    将明文密码加密为 bcrypt 哈希字符串
    """
    return pwd_context.hash(password)


def create_access_token(subject: Union[int, str]) -> str:
    """
    生成 JWT Access Token
    :param subject: 一般传入用户 ID
    :return: JWT 字符串
    """
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode = {
        "sub": str(subject),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> dict:
    """
    解码并校验 JWT Token
    :param token: JWT 字符串
    :return: Token payload (字典)
    :raises AuthException: Token 无效或已过期
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError:
        raise AuthException("Token 无效或已过期")
