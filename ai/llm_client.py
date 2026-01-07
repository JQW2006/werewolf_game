"""
LLM客户端封装
支持异步调用和重试机制
"""
import asyncio
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import logging

from openai import OpenAI, APIError, APITimeoutError, RateLimitError

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """LLM响应结果"""
    content: str
    success: bool
    error: Optional[str] = None
    tokens_used: int = 0
    model: str = ""


class LLMClient:
    """
    LLM客户端封装

    使用OpenAI兼容接口调用Gemini模型
    支持同步和异步调用，带有重试机制
    """

    def __init__(
        self,
        base_url: str = "https://api.openai.com/v1",
        api_key: str = "",
        model: str = "gemini-3-flash",
        max_tokens: int = 2048,  # 增大默认值，API代理对此参数处理有缩放
        temperature: float = 0.7,
        timeout: int = 60,
        max_retries: int = 3,
        use_completion_tokens: bool = True,  # 使用max_completion_tokens参数
    ):
        """
        初始化LLM客户端

        Args:
            base_url: API基础URL
            api_key: API密钥
            model: 模型名称
            max_tokens: 最大生成token数
            temperature: 温度参数
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
            use_completion_tokens: 是否使用max_completion_tokens参数（解决API代理截断问题）
        """
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
        self.max_retries = max_retries
        self.use_completion_tokens = use_completion_tokens

        # 创建OpenAI客户端
        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
        )

        # 用于并发控制的信号量
        self._semaphore: Optional[asyncio.Semaphore] = None

    def with_model(self, model: str) -> "LLMClient":
        """
        创建一个使用指定模型的新客户端实例

        Args:
            model: 模型名称

        Returns:
            新的LLMClient实例，使用指定的模型
        """
        return LLMClient(
            base_url=self.base_url,
            api_key=self.api_key,
            model=model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            timeout=self.timeout,
            max_retries=self.max_retries,
            use_completion_tokens=self.use_completion_tokens,
        )

    def _get_semaphore(self, max_concurrent: int = 5) -> asyncio.Semaphore:
        """获取或创建信号量"""
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max_concurrent)
        return self._semaphore

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """
        同步聊天接口

        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            system_prompt: 系统提示词
            temperature: 温度参数（可选，覆盖默认值）
            max_tokens: 最大token数（可选，覆盖默认值）

        Returns:
            LLMResponse对象
        """
        # 构建消息列表
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        # 使用参数或默认值
        temp = temperature if temperature is not None else self.temperature
        tokens = max_tokens if max_tokens is not None else self.max_tokens

        # 重试逻辑
        last_error = None
        for attempt in range(self.max_retries):
            try:
                # 构建API调用参数
                api_params = {
                    "model": self.model,
                    "messages": full_messages,
                    "temperature": temp,
                }

                # 使用max_completion_tokens解决API代理的截断问题
                if self.use_completion_tokens:
                    api_params["max_completion_tokens"] = tokens
                else:
                    api_params["max_tokens"] = tokens

                response = self._client.chat.completions.create(**api_params)

                content = response.choices[0].message.content or ""
                tokens_used = response.usage.total_tokens if response.usage else 0

                return LLMResponse(
                    content=content.strip(),
                    success=True,
                    tokens_used=tokens_used,
                    model=self.model,
                )

            except APITimeoutError as e:
                last_error = f"API超时: {str(e)}"
                logger.warning(f"LLM调用超时 (尝试 {attempt + 1}/{self.max_retries})")

            except RateLimitError as e:
                last_error = f"速率限制: {str(e)}"
                logger.warning(f"触发速率限制 (尝试 {attempt + 1}/{self.max_retries})")
                # 速率限制时等待更长时间
                if attempt < self.max_retries - 1:
                    import time
                    time.sleep(2 ** attempt)

            except APIError as e:
                last_error = f"API错误: {str(e)}"
                logger.error(f"API错误: {str(e)}")
                break  # API错误不重试

            except Exception as e:
                last_error = f"未知错误: {str(e)}"
                logger.error(f"未知错误: {str(e)}")
                break

        return LLMResponse(
            content="",
            success=False,
            error=last_error,
            model=self.model,
        )

    async def chat_async(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_concurrent: int = 5,
    ) -> LLMResponse:
        """
        异步聊天接口

        使用线程池执行同步调用，并通过信号量控制并发

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大token数
            max_concurrent: 最大并发数

        Returns:
            LLMResponse对象
        """
        semaphore = self._get_semaphore(max_concurrent)

        async with semaphore:
            # 在线程池中执行同步调用
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                None,
                lambda: self.chat(
                    messages=messages,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            )

    async def batch_chat_async(
        self,
        requests: List[Dict[str, Any]],
        max_concurrent: int = 5,
    ) -> List[LLMResponse]:
        """
        批量异步聊天接口

        Args:
            requests: 请求列表，每个请求包含 messages, system_prompt 等参数
            max_concurrent: 最大并发数

        Returns:
            LLMResponse列表
        """
        tasks = []
        for req in requests:
            task = self.chat_async(
                messages=req.get("messages", []),
                system_prompt=req.get("system_prompt"),
                temperature=req.get("temperature"),
                max_tokens=req.get("max_tokens"),
                max_concurrent=max_concurrent,
            )
            tasks.append(task)

        return await asyncio.gather(*tasks)

    def simple_chat(self, user_message: str, system_prompt: Optional[str] = None) -> str:
        """
        简化的聊天接口

        Args:
            user_message: 用户消息
            system_prompt: 系统提示词

        Returns:
            回复内容（失败时返回空字符串）
        """
        response = self.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
        )
        return response.content if response.success else ""

    async def simple_chat_async(
        self,
        user_message: str,
        system_prompt: Optional[str] = None
    ) -> str:
        """
        简化的异步聊天接口

        Args:
            user_message: 用户消息
            system_prompt: 系统提示词

        Returns:
            回复内容（失败时返回空字符串）
        """
        response = await self.chat_async(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt,
        )
        return response.content if response.success else ""

    def test_connection(self) -> bool:
        """
        测试API连接

        Returns:
            连接是否成功
        """
        try:
            response = self.chat(
                messages=[{"role": "user", "content": "你好"}],
                max_tokens=10,
            )
            return response.success
        except Exception as e:
            logger.error(f"连接测试失败: {str(e)}")
            return False


# 全局LLM客户端实例
_default_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取全局LLM客户端"""
    global _default_client
    if _default_client is None:
        from config.settings import get_settings
        settings = get_settings()
        _default_client = LLMClient(
            base_url=settings.llm.base_url,
            api_key=settings.llm.api_key,
            model=settings.llm.model,
            max_tokens=settings.llm.max_tokens,
            temperature=settings.llm.temperature,
            timeout=settings.llm.timeout,
            max_retries=settings.llm.max_retries,
            use_completion_tokens=settings.llm.use_completion_tokens,
        )
    return _default_client


def reset_llm_client() -> None:
    """重置全局LLM客户端"""
    global _default_client
    _default_client = None
