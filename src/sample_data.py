"""테스트가 서버에 보낼 데이터."""

from __future__ import annotations

import uuid


def new_user(**changes) -> dict:
    """부를 때마다 이메일과 비밀번호가 다른 회원을 만든다. 예: new_user(password="abc")"""
    user = {
        "first_name": "Qa",
        "last_name": "Sample",
        "dob": "1990-01-01",
        "phone": "0987654321",
        "address": {
            "street": "Street 1",
            "house_number": "1",
            "city": "Vienna",
            "state": "Vienna",
            "country": "AT",
            "postal_code": "1010",
        },
        "email": f"qa-{uuid.uuid4().hex[:12]}@example.com",
        # 서버가 유출된 적 있는 비밀번호를 거절해서 무작위로 만든다.
        # 결과 파일에서 앞부분(Secret!)을 검색하면 비밀번호가 남았는지 확인할 수 있다
        "password": f"Secret!{uuid.uuid4().hex[:12]}Z9",
    }
    return {**user, **changes}


def new_order(cart_id: str, address: dict, **changes) -> dict:
    """착불 주문을 만든다. 예: new_order(cart_id, address, payment_method="coin")"""
    order = {
        **address,
        "payment_method": "cash-on-delivery",
        "payment_details": {},
        "cart_id": cart_id,
    }
    return {**order, **changes}


def credit_card(number: str) -> dict:
    return {
        "credit_card_number": number,
        "expiration_date": "12/2030",
        "cvv": "123",
        "card_holder_name": "Qa Sample",
    }
