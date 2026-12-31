"""요청과 응답을 사람이 읽을 글로 바꾼다. 실패 메시지와 Allure 첨부가 이 글을 쓴다.

비밀번호와 토큰은 여기에서 **** 로 가리고, 다른 회원의 정보일 수 있는 응답은 내용을 남기지 않는다.
응답을 그대로 찍지 말고 이 파일의 함수를 쓴다.
"""

from __future__ import annotations

import json
import re
import shlex
from datetime import datetime, timezone

import allure
from requests import Response

# 항목 이름으로 가린다: "password": "…"
SECRET_FIELD = re.compile(r'("(?:password|access_token)":\s*)"[^"]*"')
# 값의 모양으로도 가린다: 토큰(eyJ…), 테스트가 만든 비밀번호(Secret!…).
# 응답이 잘리거나 항목 이름이 바뀌어도 남지 않는다
SECRET_VALUE = re.compile(r"eyJ[\w.-]+|Secret!\w+")

HIDDEN_BODY = "(거절 안내가 아닌 내용이 왔어요. 다른 회원의 정보일 수 있어 남기지 않았어요)"

MAX_MESSAGE_LENGTH = 300
MAX_ATTACHMENT_LENGTH = 3000

CLUE_NO_ANSWER = "서버가 잠시 응답하지 못했어요. 다른 시나리오도 함께 실패했는지 보세요."
CLUE_NO_CONNECTION = (
    "서버에서 답을 받지 못했어요. 이 시나리오만 실패했다면 요청 주소를, 여럿이 실패했다면 서버가 내려갔는지 보세요."
)
CLUE_SERVER_ERROR = "서버가 이 요청을 처리하다 오류를 냈거나 중간에서 막혔어요."
CLUE_JUST_RESET = (
    "방금 정각이 지나 서버가 초기화됐을 수 있어요. 몇 분 뒤에도 같으면 서버 동작이 바뀌었거나 기대값이 틀린 거예요."
)
CLUE_NORMAL_ANSWER = (
    "서버는 정상 형식으로 답했어요. 서버 동작이 바뀌었거나 테스트가 보낸 값 · 기대값이 틀렸을 수 있어요."
)


def hide_secrets(text: str) -> str:
    return SECRET_VALUE.sub("****", SECRET_FIELD.sub(r'\1"****"', text))


def shorten(text: str, max_length: int) -> str:
    return text if len(text) <= max_length else text[:max_length] + "…"


def has_normal_body(response: Response) -> bool:
    """204는 본문이 없는 것이 정상이고, 나머지는 JSON이어야 한다."""
    if response.status_code == 204:
        return True
    try:
        response.json()
    except ValueError:
        return False
    return True


def has_only_notice(response: Response) -> bool:
    """본문이 없거나 안내 문구 하나뿐인가. 예: {"message": "Forbidden"}"""
    if not response.content:
        return True
    try:
        body = response.json()
    except ValueError:
        return False
    return isinstance(body, dict) and list(body) == ["message"] and isinstance(body["message"], str)


def must_hide(response: Response) -> bool:
    """다른 회원의 정보일 수 있어 남기면 안 되는 응답인가.

    notice_only 는 ToolshopApi 가 거절되어야 하는 조회의 응답에 붙인다.
    403 으로 거절하면서 정보를 함께 보낼 수도 있어서 상태 코드가 아니라 본문을 보고 정한다.
    """
    return getattr(response, "notice_only", False) and not has_only_notice(response)


def total_text(response: Response) -> str:
    """목록 응답에서 전체 개수(total)만 남긴다."""
    try:
        body = response.json()
    except ValueError:
        body = None
    total = body.get("total") if isinstance(body, dict) else None
    count = f"total은 {total}" if isinstance(total, int) else "숫자로 된 total이 없음"
    return f"({count}. 다른 회원의 정보가 섞였을 수 있어 목록은 남기지 않았어요)"


def response_text(response: Response, indent: int | None = None) -> str:
    if must_hide(response):
        return HIDDEN_BODY
    # total_only 는 ToolshopApi 가 회원마다 다른 목록의 응답에 붙인다. 오류 안내는 그대로 보여 준다
    if getattr(response, "total_only", False) and not has_only_notice(response):
        return total_text(response)
    try:
        text = json.dumps(response.json(), ensure_ascii=False, indent=indent)
    except ValueError:
        text = response.text or "(본문 없음)"
    return hide_secrets(text)


def find_clue(could_be_reset: bool = True) -> str:
    """서버가 정상 형식으로 답했을 때의 단서. 서버는 매시 정각에 데이터를 모두 지운다."""
    just_reset = datetime.now(timezone.utc).minute < 5
    return CLUE_JUST_RESET if just_reset and could_be_reset else CLUE_NORMAL_ANSWER


def failure_text(title: str, response: Response, clue: str, expected: str = "", actual: str = "") -> str:
    lines = [title]
    if expected:
        lines.append(f"  기대: {expected}")
    if actual:
        lines.append(f"  실제: {actual}")
    lines.append(f"  요청: {response.request.method} {response.request.path_url}")
    lines.append(f"  응답: {shorten(response_text(response), MAX_MESSAGE_LENGTH)}")
    lines.append(f"  단서: {clue}")
    return "\n".join(lines)


def curl_command(method: str, url: str, body: dict | None, has_token: bool) -> str:
    parts = [f"curl -X {method} {shlex.quote(url)}", "-H 'Accept: application/json'"]
    if has_token:
        parts.append('-H "Authorization: Bearer $TOKEN"')
    if body is not None:
        parts.append("-H 'Content-Type: application/json'")
        parts.append(f"-d {shlex.quote(json.dumps(body, ensure_ascii=False))}")
    return " \\\n  ".join(parts)


def attach_call(
    name: str, method: str, url: str, body: dict | None, has_token: bool, called_at: datetime, answer: str
) -> None:
    """요청 하나를 Allure 첨부 하나로 남긴다. 토큰 값은 받지 않는다."""
    sent = "(없음)" if body is None else json.dumps(body, ensure_ascii=False, indent=2)
    text = f"""요청: {method} {url}
호출 시각(UTC): {called_at:%Y-%m-%d %H:%M:%S}

보낸 값:
{sent}

{answer}

같은 요청 다시 보내기 ($TOKEN 과 **** 자리에는 직접 값을 넣는다):
{curl_command(method, url, body, has_token)}
"""
    allure.attach(hide_secrets(text), name=hide_secrets(name), attachment_type=allure.attachment_type.TEXT)
