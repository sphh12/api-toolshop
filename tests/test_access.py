"""권한 시나리오. 로그인하지 않은 사람과 일반 고객이 할 수 없는 일을 확인한다."""

from __future__ import annotations

import allure
from allure import severity_level

from src.checks import expect_status, expect_value
from src.sample_data import new_order
from src.toolshop_api import ToolshopApi

pytestmark = allure.feature("권한")


@allure.title("ACCESS-01 로그인하지 않으면 주문할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_access_01_order_without_login(api: ToolshopApi, cart_id: str, address: dict):
    # 1. 준비: 일반 상품 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 토큰 없이 주문한다"):
        response = api.create_order(new_order(cart_id, address))
        expect_status(response, 401, "로그인하지 않은 주문은 거절되어야 해요")
        assert expect_value(response, "message") == "Unauthorized", "거절 이유가 달라요"


@allure.title("ACCESS-02 다른 회원의 주문은 볼 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_access_02_order_of_another_member(api: ToolshopApi, order_id: str, other_token: str):
    # 1. 준비: 회원 A의 주문(order_id), 회원 B(other_token)
    with allure.step("2. 회원 B가 회원 A의 주문을 조회한다"):
        response = api.get_order(order_id, other_token)
        expect_status(response, 404, "다른 회원의 주문은 보이지 않아야 해요")
        # 안내 문구 말고 다른 내용이 하나라도 있으면 주문이 새어 나온 것이다
        body = response.json()
        assert body == {"message": "Requested item not found"}, "안내 문구만 있어야 해요"


@allure.title("ACCESS-03 고객은 회원 목록과 매출을 볼 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_access_03_admin_pages(api: ToolshopApi, token: str):
    # 1. 준비: 새 회원(token)
    with allure.step("2. 회원 목록을 조회한다"):
        response = api.get_all_users(token)
        expect_status(response, 403, "고객의 회원 목록 조회는 거절되어야 해요")
        assert expect_value(response, "message") == "Forbidden", "거절 이유가 달라요"

    with allure.step("3. 나라별 매출을 조회한다"):
        response = api.get_sales_report(token)
        expect_status(response, 403, "고객의 매출 조회는 거절되어야 해요")
        assert expect_value(response, "message") == "Forbidden", "거절 이유가 달라요"


@allure.title("ACCESS-04 고객은 상품을 삭제할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_access_04_delete_product(api: ToolshopApi, token: str):
    # 1. 준비: 새 회원(token)
    with allure.step("2. 없는 상품 번호로 삭제를 요청한다"):
        response = api.delete_missing_product(token)
        expect_status(response, 403, "고객의 상품 삭제는 거절되어야 해요")
        assert expect_value(response, "message") == "Forbidden", "거절 이유가 달라요"
