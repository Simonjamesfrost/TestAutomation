"""Tests for agents/pom_generator/naming.py"""

import pytest
from agents.pom_generator.naming import route_to_class_name, label_to_field_name, java_filename


@pytest.mark.parametrize("route, title, expected", [
    ("/login", "", "LoginPage"),
    ("/", "Home", "HomePage"),
    ("/", "", "HomePage"),                          # fallback when both empty
    ("/veeva/accounts/list", "", "VeevaAccountsListPage"),
    ("/dashboard", "Dashboard", "DashboardPage"),
    ("/user-profile", "", "UserProfilePage"),
    ("/api/v1/users", "", "ApiV1UsersPage"),
])
def test_route_to_class_name(route, title, expected):
    assert route_to_class_name(route, title) == expected


@pytest.mark.parametrize("label, expected", [
    ("First Name", "firstName"),
    ("Submit", "submit"),
    ("[data-testid='login-btn']", "loginBtn"),
    ("[aria-label='Close dialog']", "closeDialog"),
    ("username", "username"),
    ("Sign In", "signIn"),
    ("", "element"),                                # empty label fallback
])
def test_label_to_field_name(label, expected):
    assert label_to_field_name(label) == expected


def test_java_filename():
    assert java_filename("LoginPage") == "LoginPage.java"
