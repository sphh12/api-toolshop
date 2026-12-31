"""응답을 확인하는 함수. 틀리면 기대값 · 실제값 · 요청 · 응답 · 단서를 한 번에 보여 준다.

expect_… : 테스트가 확인하려는 응답에 쓴다. 틀리면 "결과가 기대와 달라요"로 분류된다.
require_… : 준비 단계와 알려진 문제에 쓴다. 틀리면 "준비 단계나 테스트 코드 문제"로 분류된다.
            알려진 문제 테스트는 assert 실패를 "문제가 그대로 있다"로 센다.
            준비 실패까지 그렇게 세지 않도록 다른 예외를 낸다.
"""

from __future__ import annotations

from requests import Response

from src.report import failure_text, find_clue, must_hide


class PreparationProblem(Exception):
    """확인하려던 것이 아니라 준비 단계가 실패했을 때 낸다."""


def expect_status(response: Response, expected: int, description: str) -> None:
    __tracebackhide__ = True  # 오류 위치로 이 함수가 아니라 테스트 줄을 보여 준다
    if response.status_code != expected:
        # 회원이나 장바구니가 사라졌을 때 나오는 코드일 때만 서버 초기화를 의심한다
        clue = find_clue(could_be_reset=response.status_code in (401, 404, 422))
        raise AssertionError(_status_text(response, str(expected), description, clue))


def require_status(response: Response, expected: int | tuple[int, ...], description: str) -> None:
    """여러 코드가 괜찮으면 (200, 404)처럼 묶어서 준다."""
    __tracebackhide__ = True
    allowed = expected if isinstance(expected, tuple) else (expected,)
    if response.status_code not in allowed:
        expected_text = " · ".join(str(code) for code in allowed)
        raise PreparationProblem(_status_text(response, expected_text, description, find_clue()))


def expect_value(response: Response, path: str):
    """응답에서 값을 꺼낸다. 값이 없거나 null 이면 실패로 알린다.

    "total"                        → 14.15
    "payment.payment_method"       → "credit-card"
    "cart_items[].quantity"        → [1, 2]  (줄마다 하나씩)
    """
    __tracebackhide__ = True
    return _value(response, path, AssertionError)


def require_value(response: Response, path: str):
    __tracebackhide__ = True
    return _value(response, path, PreparationProblem)


def _status_text(response: Response, expected: str, description: str, clue: str) -> str:
    return failure_text(
        description, response, clue, expected=f"상태 코드 {expected}", actual=f"상태 코드 {response.status_code}"
    )


def _value(response: Response, path: str, error_type: type[Exception]):
    __tracebackhide__ = True
    if must_hide(response):  # 값을 돌려주면 비교가 틀렸을 때 실패 메시지에 찍힌다
        title = "거절 안내가 아닌 내용이 함께 왔어요"
        raise error_type(
            failure_text(title, response, find_clue(), expected="안내 문구만 있음", actual="다른 내용이 있음")
        )
    try:
        return _find(response.json(), path)
    except LookupError as missing:
        title = f"응답에 {missing.args[0]} 항목이 없어요"
        text = failure_text(title, response, find_clue(), expected=f"{path} 값이 있음", actual="없거나 null")
        raise error_type(text) from None


def _find(data, path: str):
    name, _, rest = path.partition(".")
    field = name.removesuffix("[]")
    value = data.get(field) if isinstance(data, dict) else None
    if value is None or (name.endswith("[]") and not isinstance(value, list)):
        raise LookupError(field)
    if not rest:
        return value
    return [_find(item, rest) for item in value] if name.endswith("[]") else _find(value, rest)
