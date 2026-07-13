"""
HTTP 客户端工具
用于调用外部 API
"""
from typing import Dict, List, Optional

import httpx

from app.log import logger
from app.settings.config import settings


class HttpClient:
    """HTTP 客户端类"""
    
    def __init__(self, base_url: str = "", timeout: int = 30, env: Optional[str] = None):
        """
        初始化 HTTP 客户端
        
        Args:
            base_url: API 基础 URL（如果提供env，则忽略此参数）
            timeout: 请求超时时间（秒）
            env: 环境名称（测试、预发布等），用于动态选择URL
        """
        if env and env in settings.ROBOT_API_URLS:
            self.base_url = settings.ROBOT_API_URLS[env].rstrip("/")
        else:
            self.base_url = base_url.rstrip("/") if base_url else settings.ROBOT_API_BASE_URL.rstrip("/")
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)
    
    async def get(self, url: str, params: Optional[Dict] = None, headers: Optional[Dict] = None) -> Dict:
        """
        发送 GET 请求
        
        Args:
            url: 请求 URL（可以是完整URL或相对路径）
            params: 查询参数
            headers: 请求头
            
        Returns:
            响应数据（JSON格式）
        """
        try:
            full_url = url if url.startswith("http") else f"{self.base_url}/{url.lstrip('/')}"
            response = await self.client.get(full_url, params=params, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"GET 请求失败: {url}, 错误: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"GET 请求异常: {url}, 错误: {str(e)}")
            raise
    
    async def post(self, url: str, data: Optional[Dict] = None, json: Optional[Dict] = None, 
                   headers: Optional[Dict] = None) -> Dict:
        """
        发送 POST 请求
        
        Args:
            url: 请求 URL（可以是完整URL或相对路径）
            data: 表单数据
            json: JSON 数据
            headers: 请求头
            
        Returns:
            响应数据（JSON格式）
        """
        try:
            full_url = url if url.startswith("http") else f"{self.base_url}/{url.lstrip('/')}"
            response = await self.client.post(full_url, data=data, json=json, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"POST 请求失败: {url}, 错误: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"POST 请求异常: {url}, 错误: {str(e)}")
            raise
    
    async def close(self):
        """关闭客户端"""
        await self.client.aclose()


# 全局 HTTP 客户端实例（需要在配置中设置基础URL）
from app.settings.config import settings
http_client = HttpClient(base_url=settings.ROBOT_API_BASE_URL)

