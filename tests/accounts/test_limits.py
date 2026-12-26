from collections.abc import Callable

import pytest
from django.core import mail
from django.test import Client, override_settings
from django.urls import reverse

from accounts.models import User
from tests.conftest import PASSWORD


@pytest.mark.parametrize("name", ["login", "admin:login"])
def test_five_wrong_passwords_block_the_login(
    client: Client, admin_user: User, name: str
) -> None:
    url = reverse(name)
    for _ in range(5):
        client.post(url, {"username": admin_user.email, "password": "wrong"})

    response = client.post(url, {"username": admin_user.email, "password": PASSWORD})

    assert b"Too many wrong passwords" in response.content
    assert "_auth_user_id" not in client.session


@override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
def test_a_stranger_cannot_block_someone_elses_login(
    client: Client, admin_user: User
) -> None:
    url = reverse("login")
    for n in range(5):  # a made-up first address changes nothing
        client.post(
            url,
            {"username": admin_user.email, "password": "wrong"},
            headers={"X-Forwarded-For": f"10.0.0.{n}, 203.0.113.5"},
        )
    right = {"username": admin_user.email, "password": PASSWORD}

    blocked = client.post(url, right, headers={"X-Forwarded-For": "203.0.113.5"})
    allowed = client.post(url, right, headers={"X-Forwarded-For": "203.0.113.9"})

    assert b"Too many wrong passwords" in blocked.content
    assert allowed.status_code == 302


def test_reset_emails_cannot_flood_a_mailbox(
    client: Client,
    make_student: Callable[..., User],
    mailoutbox: list[mail.EmailMessage],
) -> None:
    student = make_student()
    url = reverse("password_reset")
    for _ in range(3):
        client.post(url, {"email": student.email})

    response = client.post(url, {"email": student.email.upper()})

    assert b"Too many requests" in response.content
    assert len(mailoutbox) == 3


def test_resend_has_the_same_limit(client: Client, db: None) -> None:
    url = reverse("resend_verification")
    for _ in range(3):
        assert client.post(url, {"email": "a@example.com"}).status_code == 302

    assert b"Too many requests" in client.post(url, {"email": "a@example.com"}).content
