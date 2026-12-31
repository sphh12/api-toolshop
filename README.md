# Toolshop API 테스트

연습용 쇼핑몰 [Toolshop](https://practicesoftwaretesting.com)의 API를 고객이 쓰는 순서대로 부르며 확인하는 자동화 테스트예요. pytest와 requests로 만들었고 GitHub Actions에서 실행돼요.

## 무엇을 테스트하나

시나리오 32개를 7개 묶음으로 나눴어요. 단계와 기대 결과는 [테스트 계획서](docs/test-plan.md)에 있어요.

| 묶음 | 개수 | 예 |
|---|---:|---|
| 회원 · 로그인 | 6 | 가입하고 로그인하면 내 정보가 보인다 |
| 상품 | 4 | 가격 범위로 거르고 낮은 가격순으로 본다 |
| 장바구니 | 5 | 일반 상품과 대여 상품을 함께 담으면 15% 할인된다 |
| 주문 | 6 | 상품을 주문하고 내 주문에서 확인한다 |
| 권한 | 4 | 다른 회원의 주문은 볼 수 없다 |
| 실수를 바로잡는 흐름 | 3 | 카드번호를 틀린 뒤 고쳐서 주문을 끝낸다 |
| 알려진 문제 | 4 | 빈 장바구니로도 주문된다 |

**알려진 문제**는 지금 서버가 잘못 동작하는 것을 올바른 동작으로 적어 둔 테스트예요. 지금은 실패하는 것이 정상이라 `xfailed`로 표시되고 전체 결과에 영향을 주지 않아요. 서버가 고쳐지면 전체 결과가 실패로 바뀌어 알려 줘요.

시나리오는 네 유형이에요.

| 유형 | 개수 | 뜻 |
|---|---:|---|
| 정상 흐름 | 9 | 고객이 하려던 일이 끝까지 된다 |
| 막혀야 하는 요청 | 16 | 잘못된 요청을 서버가 거절한다 |
| 실수를 바로잡는 흐름 | 3 | 거절당한 뒤 고쳐서 끝까지 성공한다 |
| 알려진 문제 | 4 | 지금은 서버가 잘못 동작한다. 고쳐지면 알려 준다 |

여러 사람이 함께 쓰는 서버라서 상품 · 브랜드 · 카테고리는 바꾸지 않고, 주문은 1~2개만 해요.

## 설치와 실행

Python 3.10 이상이 필요해요.

**1. 저장소를 받아 폴더로 들어가요.** 주소는 GitHub 저장소 화면의 **Code** 버튼에 있어요.

```bash
git clone https://github.com/sphh12/api-toolshop.git
cd api-toolshop
```

**2. 처음 한 번만 설치해요.**

```bash
# macOS · Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

```powershell
# Windows
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

PowerShell에서 `activate`가 막히면 명령 프롬프트(cmd)에서 같은 줄을 실행하세요.

**3. 실행해요.** 터미널을 새로 열었다면 `activate` 줄부터 다시 실행하세요.

```bash
pytest                     # 전체 실행 (약 2분 40초)
pytest -k order_01         # ORDER-01 하나만
pytest tests/test_cart.py  # 장바구니 묶음만
```

전체 실행이 정상이면 마지막 줄이 `28 passed, 4 xfailed`예요.

GitHub Actions는 **매일 한 번**, 그리고 `main` 푸시와 풀 리퀘스트 때 자동으로 실행돼요. 직접 실행하려면 **Actions → Toolshop API 테스트 → Run workflow**를 누르세요. 실패한 테스트는 GitHub Actions에서만 한 번 더 시도해요.

매일 실행은 이렇게 동작해요.

- 한국 시간 새벽 1시 17분으로 예약했어요. GitHub이 붐비면 몇 시간 늦게 시작하고, 드물게 건너뛰기도 해요.
- 시각은 `.github/workflows/api-test.yml`의 `cron` 줄에서 바꿔요. 앞의 두 숫자가 분과 시예요(`17 1` → 1시 17분).
- 저장소에 60일 동안 활동이 없으면 GitHub이 매일 실행을 꺼요. **Actions → Toolshop API 테스트**에서 **Enable workflow**를 누르면 다시 켜져요.

## 리포트 보는 법

**1. 실행 화면 요약** — GitHub Actions에서 실행 하나를 열면 바로 보여요. 결론, 묶음별 통과 · 실패 개수, 실패 내용이 순서대로 나와요.

**2. Allure 리포트** — 요약 맨 아래 링크로 열어요. 시나리오마다 단계와 주고받은 요청 · 응답이 있어요. 링크를 열려면 GitHub에 로그인해야 해요. 브라우저에서 바로 열리지 않으면 파일을 내려받아 더블클릭하세요.

Allure 화면의 낱말은 이런 뜻이에요.

| Allure의 낱말 | 뜻 |
|---|---|
| 실패 | 결과가 기대와 달라요. 알려진 문제가 고쳐진 것도 여기에 들어가요 |
| 손상됨 | 서버 문제이거나 준비 단계 · 테스트 코드 문제예요 |
| 건너뜀 | 알려진 문제가 그대로라는 뜻이에요 |
| 설정 | 테스트 전에 하는 준비 작업(회원 만들기, 장바구니 만들기 등)이에요. 그래서 본문 단계가 2번이나 3번부터 시작하기도 해요 |
| 치명적 | 중요도가 높은 시나리오예요 |

요약의 실패 개수는 Allure의 "실패"와 "손상됨"을 더한 수예요.

내 컴퓨터에서 같은 리포트를 만들 수도 있어요. Allure 리포트에는 Node.js 22.18 이상이 필요해요. Windows에서는 `python3` 대신 `python`을 쓰세요.

```bash
pytest --alluredir=allure-results --clean-alluredir

# 요약
python3 .github/scripts/summary.py allure-results

# Allure 리포트: allure-report/index.html 이 생긴다
npx --yes allure@3.34.1 generate allure-results -c .github/allure/allurerc.mjs -o allure-report
```

## 실패했을 때 보는 순서

1. **요약의 첫 두 줄**에서 몇 개가 실패했고 어떤 분류가 몇 개인지 봐요.
2. **분류**를 보고 어디부터 볼지 정해요. 같은 서버 문제가 여러 개면 설명 하나로 묶여 있고, 제목을 펼쳐 볼 수 있어요.

   | 분류 | 어디부터 볼까 |
   |---|---|
   | 🔴 결과가 기대와 달라요 | 기대값과 실제값, 첨부된 응답 |
   | 🟡 서버 문제 | 몇 분 뒤 다시 실행. 한 시나리오만 계속 실패하면 서버 결함일 수 있어요 |
   | 🟠 준비 단계나 테스트 코드 문제 | 멈춘 단계, Allure에 나온 오류 코드 줄 |
   | 🔵 알려진 문제가 고쳐진 것 같아요 | 직접 확인한 뒤 일반 테스트로 옮기기([방법](#고쳐진-알려진-문제를-옮기는-법)) |

3. **멈춘 단계와 단서**를 읽고 **코드 위치**를 눌러요. 멈춘 테스트 코드 줄이 바로 열려요. 매시 정각에는 서버가 데이터를 모두 지워서 그 직후에 실패할 수 있어요.
4. **Allure에서 같은 시나리오**를 열어 빨간색이나 노란색 단계 아래의 요청 첨부를 봐요. 보낸 값과 받은 값, 같은 요청을 다시 보내는 `curl` 명령이 들어 있어요. 원인이 앞 단계에 있을 때도 많아서 성공한 요청도 함께 남겨요.
5. **무엇을 고칠지** 정해요. 올바른 동작의 기준은 [테스트 계획서](docs/test-plan.md)의 "기대 결과"예요.
   - 테스트가 보낸 값, 주소, 기대값이 틀렸으면 테스트를 고쳐요. 코드 위치는 **멈춘 줄**이에요. 기대값은 대개 그 줄에 있고, 보낸 값과 주소는 그 위에서 정한 줄을 찾아 고쳐요.
   - 서버가 기대 결과와 다르게 동작하면 테스트는 그대로 두고 서버 결함으로 알려요. Allure의 `curl` 명령과 받은 응답이 근거가 돼요.
6. 요약에 적힌 명령(예: `pytest -k order_01`)으로 **그 시나리오만 다시 실행**해 고쳐졌는지 확인해요.

비밀번호와 토큰은 `****`로 가려져 있어요. `curl` 명령을 쓸 때는 `****`와 `$TOKEN` 자리에 직접 만든 회원의 비밀번호와 로그인해서 받은 토큰을 넣으세요.

리포트는 누구나 볼 수 있어서, 다른 회원의 정보가 올 수 있는 응답은 "남기지 않았어요"로 나와요. 내용을 봐야 하면 Allure의 `curl` 명령을 내 컴퓨터에서 실행하세요.

- **ACCESS-03, MEMBER-06**: 서버가 거절하지 않고 다른 내용을 보냈다는 뜻이에요. 상태 코드만 남겨요.
- **내 주문 목록**(`GET /invoices`): 정상일 때도 이렇게 나와요. 주문 수(`total`)만 남겨요.

## 실패 예시로 연습하기

평소에는 모두 통과해서 실패 화면을 볼 일이 드물어요. 일부러 실수를 하나씩 넣은 테스트 6개로 원인을 찾고 고치는 연습을 할 수 있어요. 매일 실행과 기본 `pytest`에는 들어가지 않아요.

1. **실패 화면을 봐요.** **Actions → Toolshop API 테스트 → Run workflow**에서 **실패 예시 포함**을 선택하고 실행해요. 목록에 `실패 예시 포함 (일부러 실패)`로 나오고, 빨간색으로 끝나는 것이 정상이에요.
2. **원인을 찾아요.** 위의 "실패했을 때 보는 순서"대로 요약과 Allure를 읽어요.
3. **고쳐요.** 코드 위치를 열고, 그 줄이나 바로 위에서 잘못된 값을 찾아 고쳐요. 모두 한 줄만 고치면 돼요.
4. **확인해요.** `pytest --failure-examples -k example_01`이 `1 passed`로 끝나면 제대로 고친 거예요.
5. **되돌려요.** `git restore tests/test_failure_examples.py`

<details><summary>답 보기</summary>

| 예시 | 리포트의 단서 | 원인 | 고치는 법 |
|---|---|---|---|
| EXAMPLE-01 🔴 | 기대 `[1, 1]`, 실제 `[2]` | 같은 상품을 또 담으면 줄이 늘지 않고 수량이 합쳐지는데 기대값을 두 줄로 적었다 | `[1, 1]` → `[2]` |
| EXAMPLE-02 🟡 | 이 시나리오만 응답 없음, 요청 주소가 `….invalid` | 테스트가 없는 주소로 요청했다 | `.invalid` → `.com` |
| EXAMPLE-03 🟠 | 응답의 `dob`에 `must match the format Y-m-d` | 준비 단계에서 생년월일을 `일-월-연` 순서로 보냈다 | `01-01-1990` → `1990-01-01` |
| EXAMPLE-04 🔴 | 기대 200, 실제 401, 응답의 `error`가 `Unauthorized` | 틀린 비밀번호는 거절되는 것이 맞는데 성공(200)을 기대했다 | `200` → `401` |
| EXAMPLE-05 🔴 | 기대 200, 실제 404, 응답이 `Requested item not found` | 없는 상품은 찾을 수 없다고 답하는 것이 맞는데 성공(200)을 기대했다 | `200` → `404` |
| EXAMPLE-06 🔴 | 기대 200, 실제 401, 응답이 `Unauthorized` | 로그인하지 않으면 막히는 것이 맞는데 성공(200)을 기대했다 | `200` → `401` |

</details>

## 시나리오를 더하는 법

1. [테스트 계획서](docs/test-plan.md)의 표에 번호, 제목, 단계, 기대 결과를 적어요.
2. 필요한 API가 `src/toolshop_api.py`에 없으면 함수를 하나 더해요.
3. 알맞은 `tests/test_….py`에 아래 모양으로 테스트를 써요.

   ```python
   @allure.title("CART-06 없는 상품은 담을 수 없다")
   @allure.story("막혀야 하는 요청")
   @allure.severity(severity_level.NORMAL)
   def test_cart_06_missing_product(api: ToolshopApi, empty_cart_id: str):
       # 1. 준비: 빈 장바구니(empty_cart_id)
       with allure.step("2. 없는 상품을 담는다"):
           response = api.add_to_cart(empty_cart_id, "none", 1)
           expect_status(response, 422, "없는 상품은 거절되어야 해요")
           message = expect_value(response, "message")
           assert message == "The selected product id is invalid.", "거절 이유가 달라요"
   ```

4. `pytest -k cart_06`으로 하나만 실행해 확인해요.

지킬 것:

- 함수 이름은 번호로 시작해요(`CART-06` → `test_cart_06_…`). 요약의 다시 실행 명령이 이 규칙을 써요.
- `api`, `token`, `cart_id`처럼 괄호 안에 적은 이름은 `tests/conftest.py`에 있는 준비 작업이에요. 적기만 하면 테스트 전에 실행돼요.
- `@allure.story`에는 유형(`정상 흐름`, `막혀야 하는 요청`, `실수를 바로잡는 흐름`)을 적어요. 요약이 유형별로 개수를 세요.
- 상태 코드는 `expect_status`로 확인해요. 응답 값은 `expect_value(response, "message")`로 꺼내 `assert 실제값 == 기대값, "한국어 설명"`으로 비교해요. 목록은 `"cart_items[].quantity"`처럼 적으면 값만 모아 줘요.
- 로그인 응답은 통째로 비교하지 말고 필요한 값만 변수로 꺼내요. 비교가 틀리면 그 값이 기록에 남아요.
- 토큰을 넘기는 호출은 `assert` 줄에 바로 쓰지 말고 `response = …`로 먼저 받아요. 실패 기록에 토큰이 그대로 남을 수 있어요.
- 다른 회원의 정보가 올 수 있는 조회를 더할 때는 `src/toolshop_api.py`의 호출에 표시를 붙여요. 거절되어야 하는 조회는 `notice_only=True`(거절 안내만 남음), 회원마다 다른 목록은 `total_only=True`(전체 개수만 남음)예요.

## 고쳐진 알려진 문제를 옮기는 법

요약에 🔵가 나오면 서버가 고쳐진 것일 수 있어요. KNOWN-02를 예로 들면 이렇게 옮겨요.

1. `pytest -k known_02`로 다시 실행하고, Allure에서 받은 응답이 올바른 거절인지 직접 확인해요.
2. 테스트를 알맞은 파일로 옮겨요(주문이면 `tests/test_order.py`).
3. `@pytest.mark.xfail(…)` 줄을 지우고 `@allure.story("막혀야 하는 요청")`을 붙여요.
4. 새 번호를 정해 제목과 함수 이름을 함께 바꿔요. 제목은 올바른 동작으로 적어요(예: `ORDER-07 빈 장바구니로는 주문할 수 없다` → `test_order_07_…`).
5. `require_status`와 `require_value`를 `expect_status`와 `expect_value`로 바꾸고, 기대하는 상태 코드를 하나로 정해요.
6. [테스트 계획서](docs/test-plan.md)와 이 문서의 표에서 번호와 개수를 고쳐요.

## 폴더 구조

```text
├── docs/test-plan.md            테스트 계획서
├── src/
│   ├── toolshop_api.py          API 호출을 모은 클래스
│   ├── sample_data.py           회원 · 주문 · 카드 데이터
│   ├── checks.py                상태 코드와 응답 값을 확인하는 함수
│   └── report.py                실패 메시지와 Allure 첨부 글, 비밀번호 · 토큰 · 회원 정보 가리기
├── tests/
│   ├── conftest.py              준비 작업(회원, 장바구니 등)
│   ├── test_….py                묶음별 시나리오
│   └── test_failure_examples.py 일부러 실패하는 연습용 예시(골라서 실행)
└── .github/
    ├── workflows/api-test.yml   GitHub Actions 실행 순서
    ├── scripts/summary.py       실행 화면 요약
    └── allure/allurerc.mjs      Allure 리포트 설정
```
