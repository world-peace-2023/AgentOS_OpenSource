"""
业务异常体系
所有业务层异常统一继承自 BizException，便于上层统一捕获和格式化返回
"""


class BizException(Exception):
    """业务异常基类"""

    def __init__(self, message: str = "业务错误", code: int = 400):
        self.message = message
        self.code = code
        super().__init__(self.message)


class AuthException(BizException):
    """认证/鉴权异常（401）"""

    def __init__(self, message: str = "认证失败"):
        super().__init__(message, code=401)


class ForbiddenException(BizException):
    """权限不足异常（403）"""

    def __init__(self, message: str = "权限不足"):
        super().__init__(message, code=403)


class NotFoundException(BizException):
    """资源不存在异常（404）"""

    def __init__(self, message: str = "资源不存在"):
        super().__init__(message, code=404)


class ValidationException(BizException):
    """参数校验异常（422）"""

    def __init__(self, message: str = "参数校验失败"):
        super().__init__(message, code=422)


class DuplicateException(BizException):
    """数据重复异常（409）"""

    def __init__(self, message: str = "数据已存在"):
        super().__init__(message, code=409)
