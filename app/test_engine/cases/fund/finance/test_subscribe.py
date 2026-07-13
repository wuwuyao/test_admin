"""
理财申购 - 预发布环境接口测试
"""

import os

import httpx
import pytest

BASE_URL = os.getenv("PRE_BASE_URL", "https://devapi.dev6688.me")


def test_purchase_preparation_smoke():
    """
    基础冒烟用例：验证接口可正常返回 200
    POST /financial/v2/purchase/purchase-preparation
    Content-Type: application/x-www-form-urlencoded
    """
    url = f"{BASE_URL}/financial/v2/purchase/purchase-preparation"
    form = {
        "amount": "100",  # 金额，示例值
        "autoPurchase": "false",  # 是否自动续购
        "productNo": "DEMO001",  # 理财产品编号，示例值
    }

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, data=form)

    assert resp.status_code == 200, f"status={resp.status_code}, body={resp.text}"


@pytest.mark.parametrize(
    "amount, auto_purchase, product_no, case_name",
    [
        ("100", "false", "DEMO001", "正常申购-100-不续购"),
        ("1000", "true", "DEMO001", "正常申购-1000-自动续购"),
        ("0.01", "false", "DEMO002", "正常申购-最小金额"),
    ],
)
def test_purchase_preparation_multi_cases(amount, auto_purchase, product_no, case_name):
    """
    多个理财申购场景：
    - 不同金额
    - 是否自动续购
    - 不同产品编号
    """
    url = f"{BASE_URL}/financial/v2/purchase/purchase-preparation"
    form = {
        "amount": amount,
        "autoPurchase": auto_purchase,
        "productNo": product_no,
    }

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, data=form)

    assert resp.status_code == 200, f"[{case_name}] status={resp.status_code}, body={resp.text}"


