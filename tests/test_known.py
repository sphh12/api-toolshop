"""알려진 문제. 올바른 동작을 적어 두었고, 지금은 실패하는 것이 정상이다.

평소에는 xfailed 로 표시되고 전체 결과는 성공이다. 서버가 고쳐지면 전체 결과가 실패로 바뀌어 알려 준다.
그때는 xfail 표시를 지우고 알맞은 묶음의 일반 테스트로 옮긴다(방법은 README).

문제가 그대로인지 보는 마지막 검사만 assert 로 쓴다. 그 앞 단계는 require_… 로 확인해야
준비 실패를 "문제가 그대로 있다"로 잘못 세지 않는다.
"""

from __future__ import annotations

import allure
import pytest
from allure import severity_level

from src.checks import require_status, require_value
from src.sample_data import new_order
from src.toolshop_api import ToolshopApi

pytestmark = [
    allure.feature("알려진 문제"),
    allure.story("알려진 문제"),
    allure.description("건너뜀은 문제가 그대로라는 뜻이고, 실패는 고쳐졌다는 뜻이에요."),
]

# 주문을 받았거나(201) 주문 내용 때문에 거절한 코드. 로그인이 풀린 401 처럼 다른 이유로 막힌 것은 넣지 않는다
ORDER_ANSWERS = (201, 400, 404, 409, 422)


@allure.title("KNOWN-01 다른 회원이 내 주문 상태를 바꿀 수 있다")
@allure.severity(severity_level.CRITICAL)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="다른 회원이 바꿔도 200을 주고 실제로 바뀐다")
def test_known_01_change_status_of_another_member(api: ToolshopApi, token: str, order_id: str, other_token: str):
    # 1. 준비: 회원 A(token)의 주문(order_id), 회원 B(other_token)
    with allure.step("2. 회원 B가 회원 A의 주문 상태를 SHIPPED로 바꾼다"):
        change = api.change_order_status(order_id, "SHIPPED", other_token)
        require_status(change, (200, 403, 404), "문제가 그대로인지 판단할 수 없는 응답이에요")

    with allure.step("3. 회원 A가 주문을 조회해 바뀌었는지 확인한다"):
        response = api.get_order(order_id, token)
        require_status(response, 200, "내 주문이 나와야 해요")
        order_status = require_value(response, "status")
        assert change.status_code != 200, f"다른 회원의 요청이 거절되지 않았어요. 지금 주문 상태: {order_status}"
        assert order_status != "SHIPPED", "거절했다고 답했지만 주문 상태가 바뀌었어요"


@allure.title("KNOWN-02 빈 장바구니로도 주문된다")
@allure.severity(severity_level.NORMAL)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="빈 장바구니로 주문해도 201을 준다")
def test_known_02_order_empty_cart(api: ToolshopApi, token: str, empty_cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 빈 장바구니(empty_cart_id), 청구지(address)
    with allure.step("2. 빈 장바구니로 주문한다"):
        order = api.create_order(new_order(empty_cart_id, address), token)
        require_status(order, ORDER_ANSWERS, "문제가 그대로인지 판단할 수 없는 응답이에요")

    with allure.step("3. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        require_status(response, 200, "내 주문 목록이 나와야 해요")
        order_count = require_value(response, "total")
        assert order.status_code != 201, "빈 장바구니 주문이 거절되지 않았어요"
        assert order_count == 0, "거절했다고 답했지만 주문이 남았어요"


@allure.title("KNOWN-03 이미 주문한 장바구니로 또 주문된다")
@allure.severity(severity_level.CRITICAL)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="같은 장바구니로 다시 주문해도 201을 준다")
def test_known_03_order_same_cart_twice(api: ToolshopApi, token: str, cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 일반 상품 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 주문한다"):
        first_order = api.create_order(new_order(cart_id, address), token)
        require_status(first_order, 201, "첫 주문이 만들어져야 해요")

    with allure.step("3. 같은 장바구니로 다시 주문한다"):
        second_order = api.create_order(new_order(cart_id, address), token)
        require_status(second_order, ORDER_ANSWERS, "문제가 그대로인지 판단할 수 없는 응답이에요")

    with allure.step("4. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        require_status(response, 200, "내 주문 목록이 나와야 해요")
        order_count = require_value(response, "total")
        assert second_order.status_code != 201, "이미 주문한 장바구니의 주문이 거절되지 않았어요"
        assert order_count == 1, "거절했다고 답했지만 주문이 또 생겼어요"


@allure.title("KNOWN-04 없는 장바구니로 주문하면 거절되지만 빈 주문이 남는다")
@allure.severity(severity_level.NORMAL)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="404로 거절하면서 합계가 없는 주문이 1개 생긴다")
def test_known_04_rejected_order_remains(api: ToolshopApi, token: str, address: dict):
    # 1. 준비: 새 회원(token), 청구지(address)
    with allure.step("2. 없는 장바구니 번호로 주문한다"):
        response = api.create_order(new_order("none", address), token)
        require_status(response, 404, "없는 장바구니는 거절되어야 해요")

    with allure.step("3. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        require_status(response, 200, "내 주문 목록이 나와야 해요")
        order_count = require_value(response, "total")
        assert order_count == 0, "거절된 주문이 남아 있으면 안 돼요"
