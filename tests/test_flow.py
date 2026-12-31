"""실수를 바로잡는 흐름. 거절당한 뒤 고쳐서 끝까지 갈 수 있는지 확인한다."""

from __future__ import annotations

import allure
from allure import severity_level
from pytest import approx

from src.checks import expect_status, expect_value
from src.sample_data import credit_card, new_order, new_user
from src.toolshop_api import ToolshopApi

pytestmark = [allure.feature("실수를 바로잡는 흐름"), allure.story("실수를 바로잡는 흐름")]


@allure.title("FLOW-01 카드번호를 틀린 뒤 고쳐서 주문을 끝낸다")
@allure.severity(severity_level.CRITICAL)
def test_flow_01_fix_card_number(api: ToolshopApi, token: str, product: dict, cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 일반 상품(product) 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 틀린 카드번호로 결제를 확인한다"):
        response = api.check_payment(credit_card("1111-1111-1111"))
        expect_status(response, 422, "틀린 카드번호는 거절되어야 해요")

    with allure.step("3. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        expect_status(response, 200, "내 주문 목록이 나와야 해요")
        assert expect_value(response, "total") == 0, "아직 주문이 없어야 해요"

    with allure.step("4. 카드번호를 고쳐 결제를 확인한다"):
        card = credit_card("1111-1111-1111-1111")
        response = api.check_payment(card)
        expect_status(response, 200, "고친 카드번호는 통과해야 해요")
        assert expect_value(response, "message") == "Payment was successful", "결제 확인 문구가 달라요"

    with allure.step("5. 신용카드로 주문한다"):
        order = new_order(cart_id, address, payment_method="credit-card", payment_details=card)
        response = api.create_order(order, token)
        expect_status(response, 201, "주문이 만들어져야 해요")
        order_id = expect_value(response, "id")

    with allure.step("6. 내 주문을 조회한다"):
        response = api.get_order(order_id, token)
        expect_status(response, 200, "내 주문이 나와야 해요")
        assert expect_value(response, "total") == approx(product["price"], abs=0.01), "주문 합계가 상품 가격과 달라요"
        assert expect_value(response, "payment.payment_method") == "credit-card", "결제 수단이 달라요"


@allure.title("FLOW-02 수량을 0으로 바꾸려다 거절된 뒤 2개로 주문한다")
@allure.severity(severity_level.NORMAL)
def test_flow_02_fix_quantity(api: ToolshopApi, token: str, product: dict, cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 일반 상품(product) 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 수량을 0으로 바꾼다"):
        response = api.change_quantity(cart_id, product["id"], 0)
        expect_status(response, 422, "수량 0은 거절되어야 해요")
        errors = expect_value(response, "errors")
        assert "quantity" in errors, "수량 때문에 거절되어야 해요"

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        quantities = expect_value(response, "cart_items[].quantity")
        assert quantities == [1], "거절된 뒤에도 수량이 1 그대로여야 해요"

    with allure.step("4. 수량을 2로 바꾼다"):
        response = api.change_quantity(cart_id, product["id"], 2)
        expect_status(response, 200, "수량이 바뀌어야 해요")

    with allure.step("5. 주문한다"):
        response = api.create_order(new_order(cart_id, address), token)
        expect_status(response, 201, "주문이 만들어져야 해요")
        order_id = expect_value(response, "id")

    with allure.step("6. 내 주문을 조회한다"):
        response = api.get_order(order_id, token)
        expect_status(response, 200, "내 주문이 나와야 해요")
        total = expect_value(response, "total")
        assert expect_value(response, "invoicelines[].quantity") == [2], "2개짜리 상품 한 줄을 주문해야 해요"
        assert total == approx(product["price"] * 2, abs=0.01), "주문 합계가 상품 2개 가격과 달라요"


@allure.title("FLOW-03 로그인하지 않아 막힌 주문을 로그인한 뒤 끝낸다")
@allure.severity(severity_level.CRITICAL)
def test_flow_03_log_in_and_finish_order(api: ToolshopApi, product: dict, cart_id: str, address: dict):
    # 1. 준비: 일반 상품(product) 1개를 담은 장바구니(cart_id), 청구지(address)
    order = new_order(cart_id, address)
    user = new_user()

    with allure.step("2. 토큰 없이 주문한다"):
        expect_status(api.create_order(order), 401, "로그인하지 않은 주문은 거절되어야 해요")

    with allure.step("3. 가입한다"):
        expect_status(api.register(user), 201, "회원이 만들어져야 해요")

    with allure.step("4. 틀린 비밀번호로 로그인한다"):
        expect_status(api.login(user["email"], "wrong"), 401, "로그인이 거절되어야 해요")

    with allure.step("5. 맞는 비밀번호로 로그인한다"):
        response = api.login(user["email"], user["password"])
        expect_status(response, 200, "로그인되어야 해요")
        token = expect_value(response, "access_token")

    with allure.step("6. 처음 장바구니로 주문한다"):
        response = api.create_order(order, token)
        expect_status(response, 201, "로그인하기 전에 담은 장바구니로 주문되어야 해요")
        assert expect_value(response, "total") == approx(product["price"], abs=0.01), "주문 합계가 상품 가격과 달라요"

    with allure.step("7. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        expect_status(response, 200, "내 주문 목록이 나와야 해요")
        assert expect_value(response, "total") == 1, "성공한 주문 1개만 있어야 해요"
