"""상품 시나리오. 여러 사람이 쓰는 서버라서 조회만 한다."""

from __future__ import annotations

import allure
from allure import severity_level

from src.checks import expect_status, expect_value
from src.toolshop_api import ToolshopApi

pytestmark = allure.feature("상품")


@allure.title("PRODUCT-01 이름으로 상품을 찾는다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_product_01_search_by_name(api: ToolshopApi):
    with allure.step("1. pliers를 검색한다"):
        response = api.search_products("pliers")
        expect_status(response, 200, "검색 결과가 나와야 해요")
        names = expect_value(response, "data[].name")
        assert names != [], "검색 결과가 1개 이상이어야 해요"
        wrong_names = [name for name in names if "pliers" not in name.lower()]
        assert wrong_names == [], "이름에 pliers가 없는 상품이 나왔어요"


@allure.title("PRODUCT-02 가격 범위로 거르고 낮은 가격순으로 본다")
@allure.story("정상 흐름")
@allure.severity(severity_level.NORMAL)
def test_product_02_filter_and_sort_by_price(api: ToolshopApi):
    with allure.step("1. 가격 10~30인 상품을 낮은 가격순으로 조회한다"):
        response = api.get_products("between=price,10,30&sort=price,asc")
        expect_status(response, 200, "상품 목록이 나와야 해요")
        prices = expect_value(response, "data[].price")
        assert prices != [], "조회 결과가 1개 이상이어야 해요"
        wrong_prices = [price for price in prices if not 10 <= price <= 30]
        assert wrong_prices == [], "가격이 10~30을 벗어난 상품이 나왔어요"
        assert prices == sorted(prices), "낮은 가격순이 아니에요"

    # 낮은 가격순의 첫 쪽에는 싼 상품만 나와서, 30을 넘는 상품이 섞여도 보이지 않는다
    with allure.step("2. 같은 가격 범위를 높은 가격순으로 조회한다"):
        response = api.get_products("between=price,10,30&sort=price,desc")
        expect_status(response, 200, "상품 목록이 나와야 해요")
        prices = expect_value(response, "data[].price")
        assert prices != [], "조회 결과가 1개 이상이어야 해요"
        wrong_prices = [price for price in prices if not 10 <= price <= 30]
        assert wrong_prices == [], "가격이 10~30을 벗어난 상품이 나왔어요"
        assert prices == sorted(prices, reverse=True), "높은 가격순이 아니에요"


@allure.title("PRODUCT-03 목록에서 고른 상품의 상세를 본다")
@allure.story("정상 흐름")
@allure.severity(severity_level.NORMAL)
def test_product_03_see_detail(api: ToolshopApi, product: dict):
    # 1. 준비: 목록에서 고른 일반 상품(product)
    with allure.step("2. 고른 상품의 상세를 조회한다"):
        response = api.get_product(product["id"])
        expect_status(response, 200, "상품 상세가 나와야 해요")
        assert expect_value(response, "id") == product["id"], "상품 번호가 목록과 달라요"
        assert expect_value(response, "name") == product["name"], "상품 이름이 목록과 달라요"
        assert expect_value(response, "price") == product["price"], "상품 가격이 목록과 달라요"


@allure.title("PRODUCT-04 없는 상품은 찾을 수 없다고 답한다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_product_04_missing_product(api: ToolshopApi):
    with allure.step("1. 없는 상품 번호로 조회한다"):
        response = api.get_product("none")
        expect_status(response, 404, "찾을 수 없다고 답해야 해요")
        assert expect_value(response, "message") == "Requested item not found", "안내 문구가 달라요"
