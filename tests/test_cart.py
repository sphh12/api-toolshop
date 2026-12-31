"""장바구니 시나리오. 장바구니는 로그인하지 않아도 쓸 수 있다."""

from __future__ import annotations

import allure
from allure import severity_level

from src.checks import PreparationProblem, expect_status, expect_value
from src.report import failure_text, find_clue
from src.toolshop_api import ToolshopApi

pytestmark = allure.feature("장바구니")


@allure.title("CART-01 상품을 담고 수량을 바꾼다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_cart_01_change_quantity(api: ToolshopApi, product: dict, cart_id: str):
    # 1. 준비: 일반 상품(product) 1개를 담은 장바구니(cart_id)
    with allure.step("2. 수량을 2개로 바꾼다"):
        response = api.change_quantity(cart_id, product["id"], 2)
        expect_status(response, 200, "수량이 바뀌어야 해요")

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        quantities = expect_value(response, "cart_items[].quantity")
        assert quantities == [2], "장바구니에 2개짜리 상품 한 줄만 있어야 해요"


@allure.title("CART-02 상품을 빼면 목록과 할인이 함께 바뀐다")
@allure.story("정상 흐름")
@allure.severity(severity_level.NORMAL)
def test_cart_02_remove_product(api: ToolshopApi, product: dict, cart_id: str, rental_product: dict):
    with allure.step("1. 일반 상품이 담긴 장바구니에 대여 상품도 담는다"):
        response = api.add_to_cart(cart_id, rental_product["id"], 1)
        expect_status(response, 200, "대여 상품이 담겨야 해요")

    with allure.step("2. 대여 상품을 뺀다"):
        response = api.remove_from_cart(cart_id, rental_product["id"])
        expect_status(response, 204, "상품이 빠져야 해요")
        body = response.text
        assert body == "", "본문이 없어야 해요"

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        product_ids = expect_value(response, "cart_items[].product_id")
        assert product_ids == [product["id"]], "일반 상품만 남아야 해요"
        # 할인이 없으면 null 이라서 expect_value 를 쓰지 않는다
        discount = response.json().get("additional_discount_percentage", "항목 없음")
        assert discount is None, "할인이 없어져야 해요"


@allure.title("CART-03 일반 상품과 대여 상품을 함께 담으면 15% 할인된다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_cart_03_discount_with_rental(api: ToolshopApi, product: dict, cart_id: str, rental_product: dict):
    # 1. 준비: 일반 상품(product) 1개를 담은 장바구니(cart_id)
    with allure.step("2. 대여 상품을 1개 담는다"):
        response = api.add_to_cart(cart_id, rental_product["id"], 1)
        expect_status(response, 200, "대여 상품이 담겨야 해요")

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        product_ids = expect_value(response, "cart_items[].product_id")
        assert sorted(product_ids) == sorted([product["id"], rental_product["id"]]), "담은 상품 두 줄이 있어야 해요"
        assert expect_value(response, "additional_discount_percentage") == 15, "할인율이 달라요"


@allure.title("CART-04 수량 0개와 -1개는 담을 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_cart_04_zero_and_negative_quantity(api: ToolshopApi, product: dict, empty_cart_id: str):
    # 1. 준비: 담을 일반 상품(product), 빈 장바구니(empty_cart_id)
    with allure.step("2. 0개를 담는다"):
        response = api.add_to_cart(empty_cart_id, product["id"], 0)
        expect_status(response, 422, "0개는 거절되어야 해요")
        errors = expect_value(response, "errors")
        assert "quantity" in errors, "수량 때문에 거절되어야 해요"

    with allure.step("3. -1개를 담는다"):
        response = api.add_to_cart(empty_cart_id, product["id"], -1)
        expect_status(response, 422, "-1개는 거절되어야 해요")
        errors = expect_value(response, "errors")
        assert "quantity" in errors, "수량 때문에 거절되어야 해요"

    with allure.step("4. 장바구니를 조회한다"):
        response = api.get_cart(empty_cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        assert expect_value(response, "cart_items") == [], "거절된 상품이 담겨 있으면 안 돼요"


@allure.title("CART-05 1개만 살 수 있는 상품은 2개 담을 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_cart_05_one_per_cart_product(api: ToolshopApi, empty_cart_id: str):
    with allure.step("1. 1개만 살 수 있는 상품(Thor Hammer)을 찾는다"):
        response = api.search_products("Thor Hammer")
        expect_status(response, 200, "검색 결과가 나와야 해요")
        found = [product for product in expect_value(response, "data") if product.get("name") == "Thor Hammer"]
        if not found:
            raise PreparationProblem(failure_text("Thor Hammer가 검색되지 않아요", response, find_clue()))
        thor_hammer = found[0]

    with allure.step("2. 빈 장바구니에 2개 담는다"):
        response = api.add_to_cart(empty_cart_id, thor_hammer["id"], 2)
        expect_status(response, 400, "2개는 거절되어야 해요")
        message = expect_value(response, "message")
        assert message == "You can only have one Thor Hammer in the cart.", "거절 이유가 달라요"

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(empty_cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        assert expect_value(response, "cart_items") == [], "거절된 상품이 담겨 있으면 안 돼요"
