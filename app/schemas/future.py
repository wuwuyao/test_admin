from typing import Optional

from pydantic import BaseModel, Field


class BaseFutureOrder(BaseModel):
    id: int
    name: Optional[str] = None
    env: str
    user_id: str
    symbol: str
    side: int
    interval_ms: Optional[int] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    amount: Optional[float] = None
    order_count: Optional[int] = None
    use_mark_price: Optional[bool] = False
    mark_price: Optional[float] = None
    status: Optional[int] = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class FutureOrderCreate(BaseModel):
    name: Optional[str] = Field(None, description="任务名称")
    env: str = Field(..., description="环境")
    user_id: str = Field(..., description="用户ID")
    symbol: str = Field(..., description="交易对")
    side: int = Field(..., description="方向: 1-买, 2-卖, 3-双向")
    interval_ms: Optional[int] = Field(None, description="频率(毫秒)")
    price_min: Optional[float] = Field(None, description="价格下限")
    price_max: Optional[float] = Field(None, description="价格上限")
    amount: Optional[float] = Field(None, description="数量")
    order_count: Optional[int] = Field(None, description="笔数")
    use_mark_price: Optional[bool] = Field(False, description="是否使用标记价格")
    mark_price: Optional[float] = Field(None, description="标记价格")
    status: Optional[int] = Field(0, description="状态")

    def create_dict(self):
        return self.model_dump(exclude_unset=True)


class FutureOrderUpdate(BaseModel):
    id: int
    name: Optional[str] = None
    env: Optional[str] = None
    user_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[int] = None
    interval_ms: Optional[int] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    amount: Optional[float] = None
    order_count: Optional[int] = None
    use_mark_price: Optional[bool] = None
    mark_price: Optional[float] = None
    status: Optional[int] = None


class FutureOrderAction(BaseModel):
    order_id: Optional[int] = Field(None, description="订单ID，所有操作时必填")
    action_type: str = Field(..., description="操作类型: start-开始, stop-停止, revoke-撤单")
