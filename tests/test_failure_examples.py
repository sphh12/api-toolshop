"""실패 예시. 실패했을 때의 화면을 보고, 원인을 찾아 고치는 연습을 할 때 쓴다.

테스트마다 실제로 하기 쉬운 실수를 하나씩 일부러 넣었다. 한 줄만 고치면 통과한다. 답은 README 에 있다.
연습이 끝나면 되돌린다: git restore tests/test_failure_examples.py

--failure-examples 를 붙이거나 이 파일을 직접 지정했을 때만 실행된다(tests/conftest.py). 매일 실행에는 들어가지 않는다.
"""

from __future__ import annotations

import allure
import pytest
from allure import severity_level

from src import toolshop_api
from src.checks import expect_status, expect_value, require_status
from src.sample_data import new_user
from src.toolshop_api import ToolshopApi

pytestmark = [
    allure.feature("실패 예시"),
    allure.story("실패 예시"),
    allure.severity(severity_level.NORMAL),
    allure.description("일부러 실수를 넣은 연습용 테스트예요. 답은 README의 「실패 예시로 연습하기」에 있어요."),
]


@allure.title("EXAMPLE-01 [일부러 실패] 같은 상품을 한 번 더 담는다")
def test_example_01_add_same_product_again(api: ToolshopApi, product: dict, cart_id: str):
    # 1. 준비: 일반 상품(product) 1개를 담은 장바구니(cart_id)
    with allure.step("2. 같은 상품을 1개 더 담는다"):
        response = api.add_to_cart(cart_id, product["id"], 1)
        expect_status(response, 200, "상품이 담겨야 해요")

    with allure.step("3. 장바구니를 조회한다"):
        response = api.get_cart(cart_id)
        expect_status(response, 200, "장바구니가 나와야 해요")
        quantities = expect_value(response, "cart_items[].quantity")
        assert quantities == [1, 1], "장바구니에 담긴 줄과 수량이 달라요"


@allure.title("EXAMPLE-02 [일부러 실패] 상품 목록을 조회한다")
def test_example_02_product_list(api: ToolshopApi, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(toolshop_api, "BASE_URL", "https://api.practicesoftwaretesting.invalid")
    with allure.step("1. 상품 목록을 조회한다"):
        response = api.get_products("is_rental=false")
        expect_status(response, 200, "상품 목록이 나와야 해요")


@allure.title("EXAMPLE-03 [일부러 실패] 새 회원으로 로그인한다")
def test_example_03_log_in(api: ToolshopApi):
    user = new_user(dob="01-01-1990")
    with allure.step("1. 준비: 회원을 만든다"):
        response = api.register(user)
        require_status(response, 201, "새 회원이 만들어져야 해요")

    with allure.step("2. 로그인한다"):
        response = api.login(user["email"], user["password"])
        expect_status(response, 200, "로그인되어야 해요")


@allure.title("EXAMPLE-04 [일부러 실패] 틀린 비밀번호로 로그인한다")
def test_example_04_wrong_password(api: ToolshopApi):
    user = new_user()
    with allure.step("1. 준비: 회원을 만든다"):
        response = api.register(user)
        require_status(response, 201, "새 회원이 만들어져야 해요")

    with allure.step("2. 틀린 비밀번호로 로그인한다"):
        response = api.login(user["email"], "wrong")
        expect_status(response, 200, "틀린 비밀번호로 로그인한 결과가 달라요")


@allure.title("EXAMPLE-05 [일부러 실패] 없는 상품을 조회한다")
def test_example_05_missing_product(api: ToolshopApi):
    with allure.step("1. 없는 상품 번호로 조회한다"):
        response = api.get_product("none")
        expect_status(response, 200, "없는 상품을 조회한 결과가 달라요")


@allure.title("EXAMPLE-06 [일부러 실패] 로그인하지 않고 내 정보를 조회한다")
def test_example_06_my_info_without_login(api: ToolshopApi):
    with allure.step("1. 토큰 없이 내 정보를 조회한다"):
        response = api.get_my_info()
        expect_status(response, 200, "로그인하지 않고 조회한 결과가 달라요")
