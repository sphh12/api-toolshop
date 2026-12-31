"""Toolshop API 호출을 한곳에 모은 클래스.

화면 테스트의 Page Object 와 같은 역할이다. 주소나 인증 방식이 바뀌면 이 파일만 고친다.
응답을 그대로 돌려주고, 맞는지 판단하는 일은 테스트가 한다.
API 문서: https://api.practicesoftwaretesting.com/api/documentation
"""

from __future__ import annotations

from datetime import datetime, timezone

import requests
from requests import Response

from src.report import (
    CLUE_NO_ANSWER,
    CLUE_NO_CONNECTION,
    CLUE_SERVER_ERROR,
    MAX_ATTACHMENT_LENGTH,
    attach_call,
    failure_text,
    has_normal_body,
    hide_secrets,
    response_text,
    shorten,
)

BASE_URL = "https://api.practicesoftwaretesting.com"
TIMEOUT_SECONDS = 15
SERVER_PROBLEM_TITLE = "서버가 요청을 처리하지 못했어요"


class ServerProblem(Exception):
    """테스트가 확인하려던 것과 상관없이 서버가 제대로 답하지 못했을 때 낸다."""


class ToolshopApi:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["Accept"] = "application/json"

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict | None = None,
        token: str | None = None,
        notice_only: bool = False,
        total_only: bool = False,
    ) -> Response:
        """리포트가 공개되므로 다른 회원의 정보가 올 수 있는 응답은 내용을 남기지 않는다.

        notice_only: 거절 안내만 와야 하는 요청. 다른 내용이 오면 상태 코드만 남긴다.
        total_only: 회원마다 다른 목록. 전체 개수만 남긴다.
        """
        url = BASE_URL + path
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        call = {
            "method": method,
            "url": url,
            "body": body,
            "has_token": token is not None,
            "called_at": datetime.now(timezone.utc),
        }

        try:
            response = self.session.request(method, url, json=body, headers=headers, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as error:
            reason = f"응답 없음 ({type(error).__name__})"
            print(f"[API] {method} {path} → {reason}")
            attach_call(f"{method} {path} → 응답 없음", answer=f"오류: {error}", **call)
            # 주소가 틀려도 응답이 없으므로 전체 주소를 보여 준다.
            # from None: 접속 라이브러리 안쪽의 긴 오류 기록을 빼고 이 메시지만 보여 준다
            raise ServerProblem(
                f"{SERVER_PROBLEM_TITLE}\n  실제: {reason}\n  요청: {method} {url}\n  단서: {CLUE_NO_CONNECTION}"
            ) from None

        response.notice_only = notice_only
        response.total_only = total_only
        status = response.status_code
        name = f"{method} {path} → {status} ({response.elapsed.total_seconds():.2f}초)"
        print(f"[API] {hide_secrets(name)}")
        received = shorten(response_text(response, indent=2), MAX_ATTACHMENT_LENGTH)
        attach_call(name, answer=f"상태 코드: {status}\n받은 값:\n{received}", **call)

        # 중간 보안 장비가 HTML 로 403 을 주면 "막혀야 하는 요청" 테스트가 잘못 통과할 수 있어 본문도 본다.
        # 429 는 요청이 너무 많아 잠시 받지 않는다는 뜻이다
        if status >= 500 or status == 429 or not has_normal_body(response):
            actual = f"상태 코드 {status}" if has_normal_body(response) else f"상태 코드 {status}, JSON이 아닌 본문"
            clue = CLUE_NO_ANSWER if status in (429, 502, 503, 504) else CLUE_SERVER_ERROR
            raise ServerProblem(failure_text(SERVER_PROBLEM_TITLE, response, clue, actual=actual))
        return response

    # 회원 · 로그인

    def register(self, user: dict) -> Response:
        return self._request("POST", "/users/register", body=user)

    def login(self, email: str, password: str) -> Response:
        return self._request("POST", "/users/login", body={"email": email, "password": password})

    def get_my_info(self, token: str | None = None) -> Response:
        # 토큰이 없으면 거절되어야 한다
        return self._request("GET", "/users/me", token=token, notice_only=token is None)

    # 상품

    def search_products(self, keyword: str) -> Response:
        return self._request("GET", f"/products/search?q={keyword}")

    def get_products(self, filters: str) -> Response:
        """filters 예: "is_rental=false", "between=price,10,30&sort=price,asc" """
        return self._request("GET", f"/products?{filters}")

    def get_product(self, product_id: str) -> Response:
        return self._request("GET", f"/products/{product_id}")

    # 장바구니

    def create_cart(self) -> Response:
        return self._request("POST", "/carts")

    def get_cart(self, cart_id: str) -> Response:
        return self._request("GET", f"/carts/{cart_id}")

    def add_to_cart(self, cart_id: str, product_id: str, quantity: int) -> Response:
        return self._request("POST", f"/carts/{cart_id}", body={"product_id": product_id, "quantity": quantity})

    def change_quantity(self, cart_id: str, product_id: str, quantity: int) -> Response:
        body = {"product_id": product_id, "quantity": quantity}
        return self._request("PUT", f"/carts/{cart_id}/product/quantity", body=body)

    def remove_from_cart(self, cart_id: str, product_id: str) -> Response:
        return self._request("DELETE", f"/carts/{cart_id}/product/{product_id}")

    # 주문 · 결제

    def find_postcode(self, country: str, postcode: str) -> Response:
        return self._request("GET", f"/postcode-lookup?country={country}&postcode={postcode}")

    def check_payment(self, card: dict) -> Response:
        return self._request("POST", "/payment/check", body={"payment_method": "credit-card", "payment_details": card})

    def create_order(self, order: dict, token: str | None = None) -> Response:
        return self._request("POST", "/invoices", body=order, token=token)

    def get_order(self, order_id: str, token: str) -> Response:
        return self._request("GET", f"/invoices/{order_id}", token=token)

    def get_my_orders(self, token: str) -> Response:
        return self._request("GET", "/invoices", token=token, total_only=True)

    def change_order_status(self, order_id: str, status: str, token: str) -> Response:
        return self._request("PUT", f"/invoices/{order_id}/status", body={"status": status}, token=token)

    # 관리자만 쓸 수 있는 기능 (고객이 부르면 막혀야 한다)
    # 막히지 않으면 다른 회원의 정보가 오므로 조회에는 notice_only 를 붙인다

    def get_all_users(self, token: str) -> Response:
        return self._request("GET", "/users", token=token, notice_only=True)

    def get_sales_report(self, token: str) -> Response:
        return self._request("GET", "/reports/total-sales-per-country", token=token, notice_only=True)

    def delete_missing_product(self, token: str) -> Response:
        """여러 사람이 쓰는 서버라서 실제 상품을 지우지 않게 없는 번호(none)로 고정한다."""
        return self._request("DELETE", "/products/none", token=token)
