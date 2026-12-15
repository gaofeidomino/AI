import logging
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from duyi_utils.shared.file_util import get_suffix
from duyi_utils.shared.mime import IMAGE_MIME, get_mime_type
from duyi_utils.upload.aliyun import AliyunOSSConfig, AliyunOSSUploader

from app.exception.upload import UploadException
from app.model.setting_group import SettingGroup

from app.service.base import BaseService

logger = logging.getLogger(__name__)


def owned_object_key(
    image_url: str,
    *,
    bucket_name: str,
    endpoint: str,
    bucket_domain: str = "",
) -> str | None:
    """从图片地址里取出属于当前桶的对象键。外部地址返回 None。"""
    raw = image_url.strip()
    if not raw:
        return None

    if raw.startswith("/") and not raw.startswith("//"):
        host = ""
        path = raw
    else:
        parsed = urlparse(raw if "://" in raw or raw.startswith("//") else f"https://{raw}")
        host = parsed.netloc.split("@")[-1].split(":")[0].lower()
        path = parsed.path

    key = path.lstrip("/")
    if not key.startswith("uploads/") or ".." in key.split("/"):
        return None

    allowed = {
        host_name
        for host_name in (
            f"{bucket_name}.{endpoint}".lower(),
            _hostname(bucket_domain),
        )
        if host_name
    }
    if host and host not in allowed:
        return None
    return key


def _hostname(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = f"https:{raw}"
    elif "://" not in raw:
        raw = f"https://{raw}"
    return urlparse(raw).netloc.split("@")[-1].split(":")[0].lower()


class UploadService(BaseService):

    async def _get_oss_settings(self) -> dict[str, str]:
        result = await self.db.execute(
            select(SettingGroup)
            .options(selectinload(SettingGroup.settings))
            .where(SettingGroup.key == "aliyun_oss")
        )
        group = result.unique().scalar_one_or_none()
        if group is None:
            raise UploadException("OSS 上传配置未初始化")

        settings_map = {s.key: s.value for s in group.settings}
        required = {
            "oss_endpoint",
            "oss_access_key_id",
            "oss_access_key_secret",
            "oss_bucket_name",
        }
        for key in required:
            if not settings_map.get(key):
                raise UploadException(f"OSS 配置缺失: {key}")
        return settings_map

    async def generate_upload_sign(self, filename: str, file_size: int) -> dict:
        suffix = get_suffix(filename)
        if suffix is None:
            raise UploadException(f"无法获取文件后缀: {filename}")

        content_type = get_mime_type(suffix)
        if content_type is None:
            raise UploadException(f"不支持的文件类型: .{suffix}")

        if content_type not in IMAGE_MIME.values():
            raise UploadException(f"不支持的文件类型: {suffix}, 仅支持图片格式")

        oss_settings = await self._get_oss_settings()

        await self.db.commit()
        await self.db.close()

        config = AliyunOSSConfig(
            access_key_id=oss_settings["oss_access_key_id"],
            access_key_secret=oss_settings["oss_access_key_secret"],
            bucket_name=oss_settings["oss_bucket_name"],
            endpoint=oss_settings["oss_endpoint"],
            mime_types=list(IMAGE_MIME.values()),
        )

        uploader = AliyunOSSUploader(config)
        credentials = uploader.generate_upload_credentials(filename, file_size)

        bucket_domain = oss_settings.get("oss_bucket_domain", "")
        if bucket_domain and not bucket_domain.startswith(("http://", "https://")):
            bucket_domain = f"//{bucket_domain}"

        credentials["bucket_domain"] = bucket_domain
        return credentials

    async def delete_replaced_image(self, image_url: str) -> None:
        """删除已被替换的旧图。删失败只记日志，不影响已经完成的业务更新。"""
        try:
            oss_settings = await self._get_oss_settings()
        except UploadException:
            logger.warning("跳过旧图删除，OSS 配置不可用: %s", image_url)
            return

        key = owned_object_key(
            image_url,
            bucket_name=oss_settings["oss_bucket_name"],
            endpoint=oss_settings["oss_endpoint"],
            bucket_domain=oss_settings.get("oss_bucket_domain", ""),
        )
        if key is None:
            return

        config = AliyunOSSConfig(
            access_key_id=oss_settings["oss_access_key_id"],
            access_key_secret=oss_settings["oss_access_key_secret"],
            bucket_name=oss_settings["oss_bucket_name"],
            endpoint=oss_settings["oss_endpoint"],
        )
        try:
            await AliyunOSSUploader(config).delete(key)
        except Exception:
            logger.exception("删除旧图失败: %s", key)
