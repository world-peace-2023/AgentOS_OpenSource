"""
MinIO 对象存储工具类
支持文件上传、下载、删除、预签名URL生成
"""
import io
from datetime import timedelta
from minio import Minio
from minio.error import S3Error

from core.settings import settings
from core.exceptions import BizException


class MinioClient:
    """MinIO 客户端单例"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_client()
        return cls._instance

    def _init_client(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        self.bucket_name = settings.MINIO_BUCKET_NAME

    def _ensure_bucket(self):
        """确保存储桶存在"""
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
        except S3Error as e:
            raise BizException(f"MinIO 存储桶初始化失败: {e}")

    def upload_file(self, object_name: str, data: bytes, content_type: str = "application/octet-stream", length: int = -1) -> str:
        """
        上传文件到 MinIO
        :param object_name: 对象名称(路径)
        :param data: 文件二进制数据
        :param content_type: MIME类型
        :param length: 数据长度(-1自动计算)
        :return: 对象完整路径
        """
        try:
            self._ensure_bucket()
            if length == -1:
                length = len(data)
            self.client.put_object(
                self.bucket_name,
                object_name,
                io.BytesIO(data),
                length,
                content_type=content_type,
            )
            return object_name
        except S3Error as e:
            raise BizException(f"文件上传失败: {e}")

    def upload_file_stream(self, object_name: str, file_stream, length: int, content_type: str = "application/octet-stream") -> str:
        """
        上传文件流（用于大文件上传）
        """
        try:
            self._ensure_bucket()
            self.client.put_object(
                self.bucket_name,
                object_name,
                file_stream,
                length,
                content_type=content_type,
            )
            return object_name
        except S3Error as e:
            raise BizException(f"文件上传失败: {e}")

    def download_file(self, object_name: str) -> bytes:
        """
        下载文件内容
        """
        try:
            response = self.client.get_object(self.bucket_name, object_name)
            return response.read()
        except S3Error as e:
            raise BizException(f"文件下载失败: {e}")

    def get_presigned_url(self, object_name: str, expires: timedelta = timedelta(hours=1)) -> str:
        """
        生成预签名下载URL
        """
        try:
            return self.client.presigned_get_object(self.bucket_name, object_name, expires=expires)
        except S3Error as e:
            raise BizException(f"生成下载链接失败: {e}")

    def delete_file(self, object_name: str) -> None:
        """
        删除文件
        """
        try:
            self.client.remove_object(self.bucket_name, object_name)
        except S3Error as e:
            raise BizException(f"文件删除失败: {e}")

    def get_object_info(self, object_name: str) -> dict:
        """
        获取对象元信息
        """
        try:
            stat = self.client.stat_object(self.bucket_name, object_name)
            return {
                "object_name": object_name,
                "size": stat.size,
                "content_type": stat.content_type,
                "last_modified": stat.last_modified,
            }
        except S3Error as e:
            raise BizException(f"获取文件信息失败: {e}")

    def generate_object_name(self, user_id: int, file_name: str) -> str:
        """
        生成标准化的对象存储路径
        格式: uploads/{user_id}/{timestamp}_{filename}
        """
        import time
        from utils.common import generate_short_id
        timestamp = int(time.time())
        short_id = generate_short_id(8)
        return f"uploads/{user_id}/{timestamp}_{short_id}_{file_name}"


# 全局 MinIO 客户端实例
minio_client = MinioClient()
