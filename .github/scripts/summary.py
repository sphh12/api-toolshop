#!/usr/bin/env python3
"""allure-results 폴더를 읽어 GitHub Actions 실행 화면에 보여 줄 요약(Markdown)을 출력한다.

순서: 결론 한 줄 → 커밋 번호 → 묶음별 표 → 실패 → 재시도 후 통과 → 알려진 문제 → 상세 리포트 링크. 없는 항목은 생략한다.
표준 라이브러리만 쓴다. 내 컴퓨터에서도 볼 수 있다:

    pytest --alluredir=allure-results --clean-alluredir
    python .github/scripts/summary.py allure-results
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

KNOWN_ISSUE = "알려진 문제"
FAILURE_EXAMPLE = "실패 예시"
# 화면에 보이는 순서. 새 묶음이나 유형을 만들면 여기에 더한다(빠뜨리면 맨 아래에 붙는다)
GROUP_ORDER = [
    "회원 · 로그인",
    "상품",
    "장바구니",
    "주문",
    "권한",
    "실수를 바로잡는 흐름",
    FAILURE_EXAMPLE,
    KNOWN_ISSUE,
]
TYPE_ORDER = ["정상 흐름", "막혀야 하는 요청", "실수를 바로잡는 흐름", KNOWN_ISSUE]

FAILED_STATUSES = ("failed", "broken")
MAX_MESSAGE_LENGTH = 1500


class Kind(NamedTuple):
    """실패 분류."""

    name: str
    short_name: str
    todo: str


RESULT_DIFFERENT = Kind(
    "🔴 결과가 기대와 달라요",
    "🔴 결과가 다름",
    "아래 기대와 실제를 비교하고, Allure에서 보낸 값과 받은 값을 보세요",
)
SERVER_PROBLEM = Kind(
    "🟡 서버 문제",
    "🟡 서버 문제",
    "몇 분 뒤 다시 실행하세요. 같은 시나리오만 계속 실패하면 서버 결함일 수 있어요",
)
TEST_PROBLEM = Kind(
    "🟠 준비 단계나 테스트 코드 문제",
    "🟠 준비 · 코드 문제",
    "Allure에서 멈춘 단계를 열어 받은 응답과 오류가 난 코드 줄을 보세요",
)
ISSUE_FIXED = Kind(
    "🔵 알려진 문제가 고쳐진 것 같아요",
    "🔵 알려진 문제가 고쳐짐",
    "직접 확인한 뒤 일반 테스트로 옮기세요",
)
KIND_ORDER = [RESULT_DIFFERENT, SERVER_PROBLEM, TEST_PROBLEM, ISSUE_FIXED]


class Scenario:
    """시나리오 하나. 재시도했으면 결과(tries)가 여러 개다."""

    def __init__(self, tries: list[dict]) -> None:
        self.tries = tries
        self.last = tries[-1]
        self.title = self.last["name"]
        self.group = label(self.last, "feature")
        self.type = label(self.last, "story")
        self.importance = "높음" if label(self.last, "severity") == "critical" else "보통"
        self.passed = self.last["status"] == "passed"
        self.failed = self.last["status"] in FAILED_STATUSES
        self.failed_tries = [result for result in tries if result["status"] in FAILED_STATUSES]
        # 한 번이라도 결과가 달랐으면 그것을 앞세운다. 재시도 때 생긴 서버 문제가 진짜 결함을 가리지 않게 한다
        different = [result for result in self.failed_tries if kind_of(result) == RESULT_DIFFERENT]
        self.shown = (different or self.failed_tries or [self.last])[-1]
        self.kind = kind_of(self.shown)

    @property
    def command(self) -> str:
        test_id = self.title.split()[0].lower().replace("-", "_")  # ORDER-01 → order_01
        option = "--failure-examples " if self.group == FAILURE_EXAMPLE else ""
        return f"`pytest {option}-k {test_id}`"


# ── 결과 파일 읽기 ──────────────────────────────


def read_json_files(folder: Path, pattern: str) -> list[dict]:
    items = []
    for path in folder.glob(pattern):
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except ValueError:  # 쓰다가 끊긴 파일
            print(f"[summary] 읽을 수 없어 건너뜀: {path.name}", file=sys.stderr)
    return items


def read_scenarios(folder: Path) -> list[Scenario]:
    tries: dict[str, list[dict]] = {}
    # 테스트가 도중에 끊기면 덜 적힌 결과가 남는다. 끝까지 적힌 것(historyId 가 있는 것)만 센다
    results = [result for result in read_json_files(folder, "*-result.json") if "historyId" in result]
    for result in sorted(results, key=lambda item: item["start"]):
        tries.setdefault(result["historyId"], []).append(result)
    scenarios = [Scenario(items) for items in tries.values()]
    return sorted(scenarios, key=lambda item: (position(item.group, GROUP_ORDER), item.title))


def read_planned_count(folder: Path) -> int | None:
    """tests/conftest.py 가 적어 둔, 실행하기로 한 시나리오 수."""
    path = folder / "planned-count.txt"
    return int(path.read_text()) if path.exists() else None


def label(result: dict, name: str) -> str:
    return next((item["value"] for item in result.get("labels", []) if item["name"] == name), "기타")


def position(name: str, order: list[str]) -> int:
    return order.index(name) if name in order else len(order)


# ── 결과 하나에서 알아내기 ──────────────────────


def raw_message(result: dict) -> str:
    return (result.get("statusDetails") or {}).get("message") or ""


def message_of(result: dict) -> str:
    """예외 이름(AssertionError: 등)과 pytest 가 붙인 assert 줄을 떼고 사람이 읽을 글만 남긴다."""
    text = re.sub(r"^[\w.]*(AssertionError|ServerProblem|PreparationProblem): ", "", raw_message(result))
    if "\n  기대: " in text:
        text = re.sub(r"\nassert .*", "", text)
    # 비밀값은 src/report.py 에서 이미 가렸다. 공개되는 화면이라 한 번 더 가린다
    text = re.sub(r"eyJ[\w.-]+|Secret!\w+", "****", text)
    return text[:MAX_MESSAGE_LENGTH].replace("```", "'''")


def message_line(result: dict, name: str) -> str:
    """메시지에서 "실제: …", "요청: …" 같은 줄의 값을 꺼낸다."""
    found = re.search(rf"^  {name}: (.*)", message_of(result), flags=re.MULTILINE)
    return found[1] if found else ""


def kind_of(result: dict) -> Kind:
    # 알려진 문제의 검사가 틀리면 skipped 로 남는다. failed 는 검사가 통과했다는 뜻이다
    if label(result, "feature") == KNOWN_ISSUE and result["status"] == "failed":
        return ISSUE_FIXED
    if result["status"] == "failed":
        return RESULT_DIFFERENT
    if re.match(r"[\w.]*ServerProblem: ", raw_message(result)):
        return SERVER_PROBLEM
    return TEST_PROBLEM


def stopped_step(result: dict, containers: list[dict]) -> str:
    for step in result.get("steps", []):
        if step.get("status") in FAILED_STATUSES:
            return step["name"]
    # 준비 작업(fixture)은 container 파일에 따로 적히고, 앞뒤 다른 테스트의 실패도 함께 이어져 있다.
    # 이 테스트가 시작한 뒤 처음 실패한 준비 작업이 멈춘 곳이다
    fixtures = [
        fixture
        for container in containers
        if result["uuid"] in container.get("children", [])
        for fixture in container.get("befores", [])
        if fixture.get("status") in FAILED_STATUSES and fixture["start"] >= result["start"]
    ]
    if fixtures and not result.get("steps"):
        return f"준비 작업 · {min(fixtures, key=lambda fixture: fixture['start'])['name']}"
    return "단계 밖의 테스트 코드"


def code_place(result: dict) -> str:
    """멈춘 테스트 코드의 파일과 줄. GitHub Actions 에서는 누르면 그 줄이 열린다."""
    trace = (result.get("statusDetails") or {}).get("trace") or ""
    places = re.findall(r"^(tests[\\/][\w\\/]+\.py):(\d+): ", trace, flags=re.MULTILINE)
    if not places:
        return ""
    path, line = places[-1][0].replace("\\", "/"), places[-1][1]
    repository, commit = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_SHA")
    if not repository or not commit:
        return f"`{path}:{line}`"
    return f"[`{path}:{line}`](https://github.com/{repository}/blob/{commit}/{path}#L{line})"


def answers(result: dict) -> str:
    """단계에서 받은 응답. 예: POST /invoices → 422 (0.91초)"""
    names = [item["name"] for step in result.get("steps", []) for item in step.get("attachments", [])]
    return ", ".join(f"`{name}`" for name in names)


def run_time(items: list[dict]) -> str:
    # 도중에 끊긴 파일에는 끝난 시각이 없다
    milliseconds = max(item.get("stop", 0) for item in items) - min(item["start"] for item in items)
    minutes, seconds = divmod(round(milliseconds / 1000), 60)
    return f"{minutes}분 {seconds}초" if minutes else f"{seconds}초"


# ── 요약의 각 부분 ──────────────────────────────


def conclusion(scenarios: list[Scenario], planned: int | None, test_outcome: str) -> tuple[str, str]:
    """제목과 설명 한 줄. 제목의 통과 수는 묶음별 표의 합계와 같다."""
    passed = [item for item in scenarios if item.passed]
    failed = [item for item in scenarios if item.failed]
    counted = len(passed) + len(failed)
    known_count = len(scenarios) - counted
    # 실패로 세지 않지만 서버의 결함이라서 제목에서도 보이게 한다
    known_text = f" · 알려진 문제 {known_count}" if known_count else ""
    kind_counts = [(kind, sum(item.kind == kind for item in failed)) for kind in KIND_ORDER]
    kinds_text = " · ".join(f"{kind.short_name} {count}" for kind, count in kind_counts if count)

    not_run = planned - len(scenarios) if planned else 0
    if not_run > 0 or (test_outcome == "failure" and not failed):
        run_text = f" ({len(scenarios)}/{planned} 실행)" if not_run > 0 else ""
        failed_text = f", {len(failed)}개 실패: {kinds_text}" if failed else ""
        known_done = f", 알려진 문제 {known_count}개" if known_count else ""
        done_text = f"끝난 {len(scenarios)}개는 {len(passed)}개 통과{failed_text}{known_done}. " if scenarios else ""
        return f"⚠️ 테스트 중단{run_text}", f"{done_text}「테스트 실행」 단계의 로그를 보세요."
    if not counted:  # 알려진 문제만 골라 실행했을 때
        return f"✅ 실패 없음{known_text}", ""
    if not failed:
        retried_count = sum(bool(item.failed_tries) for item in passed)
        retry_text = f" · 재시도 후 통과 {retried_count}" if retried_count else ""
        types_text = ", ".join(f"{name} {len(items)}개" for name, items in by_type(passed))
        return f"✅ 전체 통과 ({len(passed)}/{counted}){retry_text}{known_text}", types_text
    passed_text = f"({len(passed)}/{counted} 통과)"
    if all(item.kind == SERVER_PROBLEM for item in scenarios):
        return (
            f"❌ 서버 문제로 확인 불가 {passed_text}",
            "모두 서버 문제로 멈췄어요. 몇 분 뒤 다시 실행하고, 그래도 같으면 서버 결함일 수 있어요.",
        )
    if all(item.kind == ISSUE_FIXED for item in failed):
        return (
            f"❌ 알려진 문제 {len(failed)}개 고쳐진 듯 {passed_text}{known_text}",
            "새로 생긴 실패는 없어요. 정말 고쳐졌는지 직접 확인하세요.",
        )
    return f"❌ {len(failed)}개 실패 {passed_text}{known_text}", f"실패 분류: {kinds_text}"


def heading(title: str) -> list[str]:
    """제목과, 어떤 코드로 실행했는지 알려 주는 커밋 번호. 내 컴퓨터에서는 커밋 번호를 뺀다."""
    lines = [f"## {title}", ""]
    repository, commit = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_SHA")
    if repository and commit:
        lines += [f"커밋 [`{commit[:7]}`](https://github.com/{repository}/commit/{commit})", ""]
    return lines


def by_type(scenarios: list[Scenario]) -> list[tuple[str, list[Scenario]]]:
    names = sorted({item.type for item in scenarios}, key=lambda name: position(name, TYPE_ORDER))
    return [(name, [item for item in scenarios if item.type == name]) for name in names]


def group_table(counted: list[Scenario]) -> list[str]:
    lines = ["| 묶음 | 확인 | ✅ 통과 | ❌ 실패 |", "|---|---:|---:|---:|"]
    for group in dict.fromkeys(item.group for item in counted):
        items = [item for item in counted if item.group == group]
        fail_count = sum(item.failed for item in items)
        fail_text = f"**{fail_count}**" if fail_count else "0"
        lines.append(f"| {group} | {len(items)} | {len(items) - fail_count} | {fail_text} |")
    fail_count = sum(item.failed for item in counted)
    lines.append(f"| **합계** | **{len(counted)}** | **{len(counted) - fail_count}** | **{fail_count}** |")
    return [*lines, ""]


def passed_list(passed: list[Scenario]) -> list[str]:
    lines = [f"<details><summary>확인한 시나리오 {len(passed)}개 보기</summary>", ""]
    for name, items in by_type(passed):
        lines += [f"**{name} {len(items)}개**", "", *(f"- ✅ {item.title}" for item in items), ""]
    return [*lines, "</details>", ""]


def failure_details(item: Scenario, containers: list[dict]) -> list[str]:
    lines = [f"**{item.title}** (중요도 {item.importance})", "", f"- 분류: {item.kind.name}"]
    lines.append(f"- 할 일: {item.kind.todo}")
    if item.kind != ISSUE_FIXED:
        lines.append(f"- 멈춘 단계: **{stopped_step(item.shown, containers)}**")
        if place := code_place(item.shown):
            lines.append(f"- 코드 위치: {place}")
    # 값만 비교한 실패는 메시지에 요청이 없다. 어떤 요청의 결과인지 여기에서 보여 준다
    if not message_line(item.shown, "요청") and (received := answers(item.shown)):
        lines.append(f"- 받은 응답: {received}")
    lines += [f"- 다시 실행: {item.command}", "", *message_block(item.shown)]

    # 시도마다 분류가 다르면 나머지 시도도 보여 준다
    for number, result in enumerate(item.tries, start=1):
        if result in item.failed_tries and kind_of(result) != item.kind:
            step = stopped_step(result, containers)
            lines += [f"{number}번째 시도는 달랐어요: {kind_of(result).name}, 멈춘 단계 **{step}**", ""]
            lines += message_block(result)
    return lines


def message_block(result: dict) -> list[str]:
    return ["```text", message_of(result), "```", ""] if message_of(result) else []


def server_problem_group(answer: str, items: list[Scenario], containers: list[dict]) -> list[str]:
    """같은 서버 문제로 멈춘 시나리오를 묶는다. 설명은 한 번만 쓰고 제목은 접어 둔다."""
    lines = [f"**{SERVER_PROBLEM.name} {len(items)}개: {answer}**", "", f"- 할 일: {SERVER_PROBLEM.todo}", ""]
    lines += [*message_block(items[0].shown), f"<details><summary>멈춘 시나리오 {len(items)}개 보기</summary>", ""]
    for item in items:
        request = message_line(item.shown, "요청")
        lines.append(f"- {item.title}: **{stopped_step(item.shown, containers)}** (`{request}`), {item.command}")
    return [*lines, "", "</details>", ""]


def failure_section(failed: list[Scenario], containers: list[dict]) -> list[str]:
    lines = [f"### ❌ 실패 {len(failed)}개", ""]
    server_groups: dict[str, list[Scenario]] = {}
    for item in failed:
        if item.kind == SERVER_PROBLEM:
            server_groups.setdefault(message_line(item.shown, "실제"), []).append(item)
    for item in failed:
        if item.kind != SERVER_PROBLEM:
            lines += failure_details(item, containers)
    for answer, items in server_groups.items():
        if len(items) > 1:
            lines += server_problem_group(answer, items, containers)
        else:
            lines += failure_details(items[0], containers)
    return lines


def first_failure(item: Scenario) -> str:
    result = item.failed_tries[0]
    title = message_of(result).partition("\n")[0]
    return f"첫 실패: {kind_of(result).short_name}" + (f", {title}" if title else "")


def make_summary(folder: Path, test_outcome: str, report_url: str) -> str:
    scenarios = read_scenarios(folder)
    containers = read_json_files(folder, "*-container.json")
    planned = read_planned_count(folder)
    if not scenarios and not planned:
        advice = (
            "「대상 서버 접속 확인」 단계가 실패했다면 서버가 내려갔거나 접속이 막힌 거예요. "
            "그 단계가 성공했다면 실패한 단계의 로그를 보세요."
        )
        return "\n".join([*heading("⚠️ 테스트 시작 실패"), advice])

    passed = [item for item in scenarios if item.passed]
    failed = [item for item in scenarios if item.failed]
    known = [item for item in scenarios if not item.passed and not item.failed]
    retried = [item for item in passed if item.failed_tries]
    print(
        f"[summary] 통과 {len(passed)}, 실패 {len(failed)}, 재시도 후 통과 {len(retried)}, 알려진 문제 {len(known)}",
        file=sys.stderr,
    )

    title, detail = conclusion(scenarios, planned, test_outcome)
    timed = [result for item in scenarios for result in item.tries] + containers
    took = f" ({run_time(timed)})" if timed else ""
    lines = [*heading(title), (detail + took).strip(), ""]
    if passed or failed:
        lines += group_table([item for item in scenarios if item.passed or item.failed])
    if passed and title.startswith("✅"):
        lines += passed_list(passed)
    if failed:
        lines += failure_section(failed, containers)
    if retried:
        lines += [f"### 🔁 재시도 후 통과 {len(retried)}개", ""]
        lines += ["한 번 실패했다가 다시 실행해서 통과했어요. 자주 나오면 확인이 필요해요.", ""]
        lines += [*(f"- {item.title} ({first_failure(item)})" for item in retried), ""]
    if known:
        lines += [f"### 🐞 알려진 문제 {len(known)}개 (서버가 아직 고쳐지지 않음 · 실패로 세지 않음)", ""]
        for item in known:
            importance = " (중요도 높음)" if item.importance == "높음" else ""
            retry = f" 🔁 재시도해서 확인했어요({first_failure(item)})" if item.failed_tries else ""
            lines.append(f"- {item.title}{importance}{retry}")
        lines.append("")
    if report_url:
        lines.append(f"📄 [단계와 요청 · 응답까지 보기 (Allure 리포트)]({report_url})")
    return "\n".join(lines).rstrip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Allure 결과로 실행 요약을 만든다")
    parser.add_argument("results", type=Path, help="allure-results 폴더")
    parser.add_argument("--test-outcome", default="", help="테스트 단계의 결과 (success 또는 failure)")
    parser.add_argument("--report-url", default="", help="Allure 리포트 주소 (없으면 링크를 뺀다)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Windows에서 파일로 내보낼 때 이모지가 깨지지 않게
    print(make_summary(args.results, args.test_outcome, args.report_url))
