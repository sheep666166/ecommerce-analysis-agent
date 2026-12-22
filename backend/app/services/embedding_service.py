import logging

from openai import OpenAI
from openai.types import Embedding

from app.config import settings
from app.services import usage_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _ordered_vectors(items: list[Embedding], expected_count: int) -> list[list[float]]:
    """按响应下标还原输入顺序，拒绝缺项、重复下标与维度不一致的批次。"""
    items = sorted(items, key=lambda item: item.index)
    if [item.index for item in items] != list(range(expected_count)):
        raise ValueError("向量服务返回的数量或位置不正确")
    vectors = [item.embedding for item in items]
    if not vectors[0] or any(len(v) != len(vectors[0]) for v in vectors):
        raise ValueError("向量服务返回的向量维度不一致")
    return vectors


def embed_texts(texts: list[str]) -> list[list[float]]:
    """按输入文本的顺序返回向量，同一批文本共用一次请求。"""
    if not texts or any(not value.strip() for value in texts):
        raise ValueError("向量输入文本不能为空")
    # 先检查独立的向量模型配置，避免用对话模型的参数发送请求。
    if not all(
        (
            settings.EMBEDDING_BASE_URL,
            settings.EMBEDDING_API_KEY,
            settings.EMBEDDING_MODEL,
        )
    ):
        raise ValueError("请配置向量模型的BaseURL、Model和APIKey")
    if settings.EMBEDDING_TIMEOUT_SECONDS <= 0:
        raise ValueError("向量请求的超时时间必须大于 0")

    # 用量按请求记录，响应校验失败也保留已经发生的消耗。
    with OpenAI(
        base_url=settings.EMBEDDING_BASE_URL,
        api_key=settings.EMBEDDING_API_KEY,
        timeout=settings.EMBEDDING_TIMEOUT_SECONDS,
        max_retries=0,
    ) as client:
        response = client.embeddings.create(
            model=settings.EMBEDDING_MODEL, input=texts, encoding_format="float"
        )  # 要求返回浮点数列表
        usage_service.record_usage(
            call_type="embedding",
            model_name=settings.EMBEDDING_MODEL,
            usage=getattr(response, "usage", None),
        )

    vectors = _ordered_vectors(response.data, len(texts))
    logger.info("本批生成 %d 条向量", len(vectors))
    return vectors
