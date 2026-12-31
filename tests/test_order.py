"""주문 시나리오. 주문하면 재고가 줄어들어서 수량은 1~2개로 한다."""

from __future__ import annotations

import allure
from allure import severity_level
from pytest import approx

from src.checks import expect_status, expect_value
from src.sample_data import credit_card, new_order
from src.toolshop_api import ToolshopApi

pytestmark = allure.feature("주문")


@allure.title("ORDER-01 상품을 주문하고 내 주문에서 확인한다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_order_01_order_and_check(api: ToolshopApi, token: str, product: dict, cart_id: str, address: dict):
    # 1~2. 준비: 새 회원(token), 일반 상품(product) 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("3. 주문한다"):
        response = api.create_order(new_order(cart_id, address), token)
        expect_status(response, 201, "주문이 만들어져야 해요")
        order_id = expect_value(response, "id")
        expect_value(response, "invoice_number")  # 송장 번호는 무작위라서 있는지만 본다

    with allure.step("4. 내 주문을 조회한다"):
        response = api.get_order(order_id, token)
        expect_status(response, 200, "내 주문이 나와야 해요")
        assert expect_value(response, "invoicelines[].product_id") == [product["id"]], "고른 상품 한 줄만 있어야 해요"
        assert expect_value(response, "invoicelines[].quantity") == [1], "주문 수량이 달라요"
        assert expect_value(response, "total") == approx(product["price"], abs=0.01), "주문 합계가 상품 가격과 달라요"
        # 서버가 10분마다 주문을 다음 단계로 넘겨서 두 상태가 모두 정상이다
        status = expect_value(response, "status")
        assert status in ("AWAITING_FULFILLMENT", "AWAITING_SHIPMENT"), "주문 직후 상태가 달라요"


@allure.title("ORDER-02 15% 할인이 주문 합계에 반영된다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_order_02_discounted_total(
    api: ToolshopApi, token: str, product: dict, cart_id: str, rental_product: dict, address: dict
):
    # 1. 준비: 새 회원(token), 일반 상품(product) 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 대여 상품도 1개 담는다"):
        response = api.add_to_cart(cart_id, rental_product["id"], 1)
        expect_status(response, 200, "대여 상품이 담겨야 해요")

    with allure.step("3. 주문한다"):
        response = api.create_order(new_order(cart_id, address), token)
        expect_status(response, 201, "주문이 만들어져야 해요")
        price_sum = product["price"] + rental_product["price"]
        discount = expect_value(response, "additional_discount_amount")
        assert expect_value(response, "subtotal") == approx(price_sum, abs=0.01), "할인 전 합계가 달라요"
        assert discount == approx(price_sum * 0.15, abs=0.01), "할인 금액이 달라요"
        assert expect_value(response, "total") == approx(price_sum * 0.85, abs=0.01), "할인된 합계가 달라요"
        order_id = expect_value(response, "id")

    with allure.step("4. 내 주문을 조회한다"):
        response = api.get_order(order_id, token)
        expect_status(response, 200, "내 주문이 나와야 해요")
        assert expect_value(response, "total") == approx(price_sum * 0.85, abs=0.01), "저장된 합계가 달라요"


@allure.title("ORDER-03 없는 결제 수단으로는 주문할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_order_03_unknown_payment_method(api: ToolshopApi, token: str, cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 일반 상품 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 결제 수단을 coin으로 주문한다"):
        response = api.create_order(new_order(cart_id, address, payment_method="coin"), token)
        expect_status(response, 422, "없는 결제 수단은 거절되어야 해요")
        error_names = list(response.json())
        assert "payment_method" in error_names, "결제 수단 때문에 거절되어야 해요"

    with allure.step("3. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        expect_status(response, 200, "내 주문 목록이 나와야 해요")
        assert expect_value(response, "total") == 0, "거절된 주문이 남아 있으면 안 돼요"


@allure.title("ORDER-04 청구지 주소를 빠뜨리면 주문할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_order_04_missing_billing_street(api: ToolshopApi, token: str, cart_id: str, address: dict):
    # 1. 준비: 새 회원(token), 일반 상품 1개를 담은 장바구니(cart_id), 청구지(address)
    with allure.step("2. 청구지 거리 이름 없이 주문한다"):
        order = new_order(cart_id, address)
        del order["billing_street"]
        response = api.create_order(order, token)
        expect_status(response, 422, "청구지가 빠진 주문은 거절되어야 해요")
        error_names = list(response.json())
        assert "billing_street" in error_names, "청구지 거리 이름 때문에 거절되어야 해요"

    with allure.step("3. 내 주문 수를 확인한다"):
        response = api.get_my_orders(token)
        expect_status(response, 200, "내 주문 목록이 나와야 해요")
        assert expect_value(response, "total") == 0, "거절된 주문이 남아 있으면 안 돼요"


@allure.title("ORDER-05 카드번호 형식이 틀리면 결제 확인에서 막힌다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_order_05_wrong_card_number(api: ToolshopApi):
    with allure.step("1. 네 자리가 모자란 카드번호로 결제를 확인한다"):
        response = api.check_payment(credit_card("1111-1111-1111"))
        expect_status(response, 422, "틀린 카드번호는 거절되어야 해요")
        errors = expect_value(response, "errors")
        # 점까지 포함한 이름 하나다
        assert "payment_details.credit_card_number" in errors, "카드번호 때문에 거절되어야 해요"


@allure.title("ORDER-06 없는 장바구니로는 주문할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_order_06_missing_cart(api: ToolshopApi, token: str, address: dict):
    # 1. 준비: 새 회원(token), 청구지(address)
    with allure.step("2. 없는 장바구니 번호로 주문한다"):
        response = api.create_order(new_order("none", address), token)
        expect_status(response, 404, "없는 장바구니는 거절되어야 해요")
        assert expect_value(response, "message") == "Requested item not found", "거절 이유가 달라요"
