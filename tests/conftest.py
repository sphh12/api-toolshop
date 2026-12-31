"""모든 테스트가 함께 쓰는 준비 작업(fixture).

서버가 매시 정각에 데이터를 모두 지우고 토큰은 300초 동안만 쓸 수 있다.
그래서 회원 · 토큰 · 장바구니를 테스트마다 새로 만든다. 끝난 뒤에는 서버가 지우므로 따로 지우지 않는다.

준비 단계는 expect_… 가 아니라 require_… 로 확인한다(이유는 src/checks.py).
"""

from __future__ import annotations

from pathlib import Path

import allure
import pytest
from requests import Response

from src.checks import PreparationProblem, require_status, require_value
from src.report import MAX_MESSAGE_LENGTH, failure_text, find_clue, hide_secrets, shorten
from src.sample_data import new_order, new_user
from src.toolshop_api import ToolshopApi


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--failure-examples", action="store_true", help="일부러 실패하는 예시도 함께 실행한다")


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """--failure-examples 를 붙이지 않으면 실패 예시를 실행 목록에 넣지 않는다."""
    if collection_path.name == "test_failure_examples.py" and not config.getoption("failure_examples"):
        return True
    return None  # 나머지 파일은 pytest 가 정한다


def pytest_assertrepr_compare(op: str, left: object, right: object) -> list[str]:
    """assert 가 틀리면 기대값과 실제값을 한국어로 보여 준다. `assert 실제값 == 기대값` 순서로 쓴다."""
    expected, actual = f"{op} {right!r}", repr(left)
    if op in ("==", "is"):
        expected = repr(right)
    elif op == "!=":
        expected = f"{right!r} 이(가) 아닌 값"
    elif op == "in" and isinstance(right, tuple):  # 상태 in ("A", "B")
        expected = " 또는 ".join(repr(choice) for choice in right)
    elif op in ("in", "not in"):  # "quantity" in 오류 이름들
        expected, actual = f"{left!r} {'있음' if op == 'in' else '없음'}", repr(right)
    lines = [f"{left!r} {op} {right!r}", f"기대: {expected}", f"실제: {actual}", f"단서: {find_clue()}"]
    return [shorten(hide_secrets(line), MAX_MESSAGE_LENGTH) for line in lines]


def pytest_collection_finish(session: pytest.Session) -> None:
    """실행할 시나리오 수를 적어 둔다. 요약이 이 수를 보고 도중에 끊긴 실행을 알아본다."""
    folder = session.config.getoption("allure_report_dir")
    if folder and not session.testsfailed:
        Path(folder, "planned-count.txt").write_text(str(len(session.items)))


@pytest.fixture(scope="session")
@allure.title("Toolshop API를 부를 준비를 한다")
def api() -> ToolshopApi:
    return ToolshopApi()


def log_in_as_new_member(api: ToolshopApi) -> str:
    user = new_user()
    require_status(api.register(user), 201, "새 회원이 만들어져야 해요")
    response = api.login(user["email"], user["password"])
    require_status(response, 200, "새 회원으로 로그인되어야 해요")
    return require_value(response, "access_token")


@pytest.fixture
@allure.title("새 회원을 만들고 로그인한다")
def token(api: ToolshopApi) -> str:
    return log_in_as_new_member(api)


@pytest.fixture
@allure.title("다른 회원을 만들고 로그인한다")
def other_token(api: ToolshopApi) -> str:
    return log_in_as_new_member(api)


def find_products(api: ToolshopApi, filters: str) -> Response:
    response = api.get_products(filters)
    require_status(response, 200, "상품 목록이 나와야 해요")
    for name in ("id", "name", "price"):  # 테스트가 쓰는 값이 모두 있는지 여기에서 확인한다
        require_value(response, f"data[].{name}")
    return response


@pytest.fixture
@allure.title("주문할 일반 상품을 고른다")
def product(api: ToolshopApi) -> dict:
    response = find_products(api, "is_rental=false")
    for item in response.json()["data"]:
        # 친환경 상품은 5% 추가 할인이 붙고, Thor Hammer 는 1개만 살 수 있어서 뺀다
        if item.get("in_stock") and not item.get("is_eco_friendly") and item["name"] != "Thor Hammer":
            return item
    raise PreparationProblem(failure_text("주문할 수 있는 일반 상품이 목록에 없어요", response, find_clue()))


@pytest.fixture
@allure.title("대여 상품을 고른다")
def rental_product(api: ToolshopApi) -> dict:
    response = find_products(api, "is_rental=true")
    items = response.json()["data"]
    if not items:
        raise PreparationProblem(failure_text("대여 상품이 목록에 없어요", response, find_clue()))
    # 대여 상품은 in_stock 이 항상 거짓이라 보지 않는다
    return items[0]


@pytest.fixture
@allure.title("빈 장바구니를 만든다")
def empty_cart_id(api: ToolshopApi) -> str:
    response = api.create_cart()
    require_status(response, 201, "장바구니가 만들어져야 해요")
    return require_value(response, "id")


@pytest.fixture
@allure.title("장바구니를 만들고 일반 상품을 1개 담는다")
def cart_id(api: ToolshopApi, product: dict) -> str:
    response = api.create_cart()
    require_status(response, 201, "장바구니가 만들어져야 해요")
    new_cart_id = require_value(response, "id")
    require_status(api.add_to_cart(new_cart_id, product["id"], 1), 200, "상품이 담겨야 해요")
    return new_cart_id


@pytest.fixture
@allure.title("우편번호로 청구지 주소를 찾는다")
def address(api: ToolshopApi) -> dict:
    response = api.find_postcode("AT", "1010")
    require_status(response, 200, "우편번호로 도시와 주를 찾아야 해요")
    # 도시와 주가 우편번호와 맞지 않으면 주문이 거절된다
    return {
        "billing_street": "Street 1",
        "billing_city": require_value(response, "city"),
        "billing_state": require_value(response, "state"),
        "billing_country": "AT",
        "billing_postal_code": "1010",
    }


@pytest.fixture
@allure.title("새 회원이 상품을 주문한다")
def order_id(api: ToolshopApi, token: str, cart_id: str, address: dict) -> str:
    response = api.create_order(new_order(cart_id, address), token)
    require_status(response, 201, "주문이 만들어져야 해요")
    return require_value(response, "id")
