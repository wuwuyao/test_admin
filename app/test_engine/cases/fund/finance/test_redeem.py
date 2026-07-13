"""
理财赎回 - 预发布环境接口测试
"""

import os

import httpx
import pytest

BASE_URL = os.getenv("PRE_BASE_URL", "https://devapi.dev6688.me")


def test_redemption_current_smoke():
    """
    基础冒烟用例：验证接口可正常返回 200
    POST /financial/v2/redemption/current
    Content-Type: application/x-www-form-urlencoded
    """
    url = f"{BASE_URL}/financial/v2/redemption/current"
    form = {
        "amount": "50",  # 赎回金额，示例值
        "productNo": "DEMO001",  # 理财产品编号，示例值
    }

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, data=form)

    assert resp.status_code == 200, f"status={resp.status_code}, body={resp.text}"


@pytest.mark.parametrize(
    "amount, product_no, case_name",
    [
        ("10", "DEMO001", "正常赎回-10"),
        ("100", "DEMO001", "正常赎回-100"),
        ("0.01", "DEMO002", "正常赎回-最小金额"),
    ],
)
def test_redemption_current_multi_cases(amount, product_no, case_name):
    """
    多个理财赎回场景：
    - 不同赎回金额
    - 不同产品编号
    """
    url = f"{BASE_URL}/financial/v2/redemption/current"
    form = {
        "amount": amount,
        "productNo": product_no,
    }

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, data=form)

    assert resp.status_code == 200, f"[{case_name}] status={resp.status_code}, body={resp.text}"


