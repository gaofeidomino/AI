from app.service.upload_service import owned_object_key

BUCKET = "ff-source"
ENDPOINT = "oss-cn-beijing.aliyuncs.com"
DOMAIN = "cdn.example.com"


def test_bucket_host_returns_key():
    key = owned_object_key(
        f"https://{BUCKET}.{ENDPOINT}/uploads/2025/06/26/abc.png",
        bucket_name=BUCKET,
        endpoint=ENDPOINT,
        bucket_domain=DOMAIN,
    )
    assert key == "uploads/2025/06/26/abc.png"


def test_cdn_domain_returns_key():
    key = owned_object_key(
        "//cdn.example.com/uploads/2025/06/26/abc.png",
        bucket_name=BUCKET,
        endpoint=ENDPOINT,
        bucket_domain=DOMAIN,
    )
    assert key == "uploads/2025/06/26/abc.png"


def test_path_only_url_returns_key():
    key = owned_object_key(
        "/uploads/2025/06/26/abc.png",
        bucket_name=BUCKET,
        endpoint=ENDPOINT,
    )
    assert key == "uploads/2025/06/26/abc.png"


def test_external_url_is_ignored():
    key = owned_object_key(
        "https://example.com/uploads/2025/06/26/abc.png",
        bucket_name=BUCKET,
        endpoint=ENDPOINT,
        bucket_domain=DOMAIN,
    )
    assert key is None


def test_non_upload_prefix_is_ignored():
    key = owned_object_key(
        f"https://{BUCKET}.{ENDPOINT}/images/abc.png",
        bucket_name=BUCKET,
        endpoint=ENDPOINT,
        bucket_domain=DOMAIN,
    )
    assert key is None
