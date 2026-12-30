"""A Windows certificate store that raises ASN.1 bad tag must not stop the bridge from starting."""

import json
import os
import ssl
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import certifi
import pytest

from muekwa_bridge import __main__ as bridge, chatgpt_account, doctor, voice_check

ENV = {"MUEKWA_PROVIDER": "ollama", "MUEKWA_MODEL": "qwen3.5:4b-4k"}
BAD_TAG = -2146881269


class ClientReady(Exception):
    pass


def failure(code: int) -> OSError:
    error = OSError("certificate enumeration failed")
    error.winerror = code
    return error


@contextmanager
def windows_stores() -> Iterator[Mock]:
    """Makes CPython read the Windows stores through ``ssl.enum_certificates``, wherever the tests run."""
    with patch.object(ssl, "sys", SimpleNamespace(platform="win32")), patch.object(
        ssl, "enum_certificates", create=True, return_value=[]
    ) as stores:
        yield stores


def check_trust(context: ssl.SSLContext) -> None:
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert context.cert_store_stats()["x509_ca"] > 0
    roots = ssl.create_default_context(cafile=certifi.where()).get_ca_certs(binary_form=True)
    assert set(roots) <= set(context.get_ca_certs(binary_form=True))


def test_the_agent_starts_when_the_windows_store_cannot_be_read() -> None:
    async def first_step(args: object, redactor: object) -> None:
        check_trust(ssl.create_default_context())
        raise ClientReady

    with windows_stores() as stores, patch.object(bridge, "_run", first_step):
        stores.side_effect = failure(BAD_TAG)
        with pytest.raises(ClientReady):
            bridge.main([])
        with pytest.raises(OSError):
            ssl.create_default_context()


@pytest.mark.parametrize("broken", [True, False])
def test_doctor_ping_reports_the_bundled_roots_only_when_it_used_them(
    broken: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    def ping(request: object, timeout: float) -> bytes:
        if broken:
            check_trust(ssl.create_default_context())
        return b'{"choices": [{}]}'

    with (
        windows_stores() as stores,
        patch.object(doctor, "send_request", ping),
        patch.object(doctor, "runtime_problem", return_value=None),
        patch.dict(os.environ, ENV),
        patch.object(sys, "argv", ["doctor", "--ping"]),
    ):
        if broken:
            stores.side_effect = failure(BAD_TAG)
        doctor.main()
    answer = json.loads(capsys.readouterr().out)
    assert answer["ping"]["ok"] is True
    assert answer.get("bundled_certificates", False) is broken


@pytest.mark.parametrize("bad_store", ["CA", "ROOT"])
def test_voice_check_reads_the_good_store_and_restores_the_loader(bad_store: str) -> None:
    def certificates(name: str) -> list:
        if name == bad_store:
            raise failure(BAD_TAG)
        return []

    async def open_voice(provider: str, env: object) -> str | None:
        check_trust(ssl.create_default_context())
        return None

    with windows_stores() as stores, patch.object(voice_check, "problem", open_voice):
        stores.side_effect = certificates
        assert voice_check.main(["openai"]) == 0
        assert [call.args[0] for call in stores.call_args_list] == ["CA", "ROOT"]
        with pytest.raises(OSError):
            ssl.create_default_context()


@pytest.mark.parametrize(("code", "purpose"), [(5, ssl.Purpose.SERVER_AUTH), (BAD_TAG, ssl.Purpose.CLIENT_AUTH)])
def test_other_store_failures_and_client_authentication_still_raise(code: int, purpose: ssl.Purpose) -> None:
    async def open_voice(provider: str, env: object) -> str | None:
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_default_certs(purpose)
        return None

    error = failure(code)
    with windows_stores() as stores, patch.object(voice_check, "problem", open_voice), pytest.raises(OSError) as raised:
        stores.side_effect = error
        voice_check.main(["openai"])
    assert raised.value is error


def test_the_account_client_is_ready_when_the_windows_store_cannot_be_read() -> None:
    with (
        windows_stores() as stores,
        patch.object(sys, "stdin", SimpleNamespace(buffer=BytesIO(b"{}"))),
        patch.object(chatgpt_account, "_answer", return_value={}) as answer,
    ):
        stores.side_effect = failure(BAD_TAG)
        assert chatgpt_account.main() == 0
    check_trust(answer.call_args.args[1]._transport._pool._ssl_context)
