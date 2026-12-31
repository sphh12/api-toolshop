"""회원 · 로그인 시나리오."""

from __future__ import annotations

from datetime import date, timedelta

import allure
from allure import severity_level

from src.checks import expect_status, expect_value
from src.sample_data import new_user
from src.toolshop_api import ToolshopApi

pytestmark = allure.feature("회원 · 로그인")


@allure.title("MEMBER-01 가입하고 로그인하면 내 정보가 보인다")
@allure.story("정상 흐름")
@allure.severity(severity_level.CRITICAL)
def test_member_01_sign_up_and_see_my_info(api: ToolshopApi):
    user = new_user()

    with allure.step("1. 가입한다"):
        response = api.register(user)
        expect_status(response, 201, "회원이 만들어져야 해요")
        field_names = list(response.json())
        assert "password" not in field_names, "가입 응답에 비밀번호가 있으면 안 돼요"

    with allure.step("2. 로그인한다"):
        response = api.login(user["email"], user["password"])
        expect_status(response, 200, "로그인되어야 해요")
        token = expect_value(response, "access_token")
        assert expect_value(response, "expires_in") == 300, "토큰을 쓸 수 있는 시간이 달라요"

    with allure.step("3. 내 정보를 조회한다"):
        response = api.get_my_info(token)
        expect_status(response, 200, "내 정보가 나와야 해요")
        assert expect_value(response, "email") == user["email"], "내 정보의 이메일이 가입한 값과 달라요"


@allure.title("MEMBER-02 비밀번호가 틀리면 로그인할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_member_02_wrong_password(api: ToolshopApi):
    user = new_user()

    with allure.step("1. 가입한다"):
        expect_status(api.register(user), 201, "회원이 만들어져야 해요")

    with allure.step("2. 틀린 비밀번호로 로그인한다"):
        response = api.login(user["email"], "wrong")
        expect_status(response, 401, "로그인이 거절되어야 해요")
        field_names = list(response.json())
        assert "access_token" not in field_names, "거절 응답에 토큰이 있으면 안 돼요"
        assert expect_value(response, "error") == "Unauthorized", "거절 이유가 달라요"


@allure.title("MEMBER-03 이미 쓰는 이메일로는 가입할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_member_03_duplicate_email(api: ToolshopApi):
    user = new_user()

    with allure.step("1. 가입한다"):
        expect_status(api.register(user), 201, "회원이 만들어져야 해요")

    with allure.step("2. 같은 이메일로 다시 가입한다"):
        response = api.register(new_user(email=user["email"]))
        expect_status(response, 409, "이미 쓰는 이메일은 거절되어야 해요")
        email_error = expect_value(response, "email")
        assert email_error == ["A customer with this email address already exists."], "거절 이유가 달라요"


@allure.title("MEMBER-04 약한 비밀번호로는 가입할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_member_04_weak_password(api: ToolshopApi):
    with allure.step("1. 비밀번호 abc로 가입한다"):
        response = api.register(new_user(password="abc"))
        expect_status(response, 422, "약한 비밀번호는 거절되어야 해요")
        error_names = list(response.json())
        assert "password" in error_names, "비밀번호 때문에 거절되어야 해요"


@allure.title("MEMBER-05 18세 미만은 가입할 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.NORMAL)
def test_member_05_under_18(api: ToolshopApi):
    with allure.step("1. 17세 생년월일로 가입한다"):
        # 17년 하고 한 달쯤 전에 태어난 사람은 오늘 17세다
        birthday = date.today() - timedelta(days=17 * 365 + 30)
        response = api.register(new_user(dob=birthday.isoformat()))
        expect_status(response, 422, "18세 미만은 거절되어야 해요")
        birthday_error = expect_value(response, "dob")
        assert birthday_error == ["Customer must be 18 years old."], "거절 이유가 달라요"


@allure.title("MEMBER-06 로그인하지 않으면 내 정보를 볼 수 없다")
@allure.story("막혀야 하는 요청")
@allure.severity(severity_level.CRITICAL)
def test_member_06_my_info_without_login(api: ToolshopApi):
    with allure.step("1. 토큰 없이 내 정보를 조회한다"):
        response = api.get_my_info()
        expect_status(response, 401, "로그인하지 않은 조회는 거절되어야 해요")
        assert expect_value(response, "message") == "Unauthorized", "거절 이유가 달라요"
