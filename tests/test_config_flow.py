"""Config, reauth, reconfigure and options flow."""

from unittest.mock import patch
import xmlrpc.client

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pfsense.const import DOMAIN

CLIENT = "custom_components.pfsense.config_flow.Client"
SETUP = "custom_components.pfsense.async_setup_entry"
INFO = {"hostname": "fw", "domain": "lan", "netgate_device_id": "abc"}
DATA = {
    "url": "https://fw",
    "username": "admin",
    "password": "old",
    "verify_ssl": False,
}
BAD_LOGIN = xmlrpc.client.Fault(
    1, "Authentication failed: Invalid username or password"
)


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    with patch(SETUP, return_value=True):
        yield


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id="abc",
        data=DATA | {"device_unique_id": "abc"},
        options={"devices": ["aa:aa:aa:aa:aa:aa"], "device_tracker_enabled": True},
    )
    entry.add_to_hass(hass)
    return entry


async def _user(hass, **result):
    with patch(CLIENT) as client:
        client.return_value.get_system_info.configure_mock(**result)
        return await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=DATA
        )


async def test_create(hass):
    result = await _user(hass, return_value=INFO)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "fw.lan"
    assert result["data"] == DATA


async def test_already_configured(hass, entry):
    result = await _user(hass, return_value=INFO)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (OSError(-2, "Name or service not known"), "cannot_connect"),
        (ConnectionRefusedError(111, "Connection refused"), "cannot_connect"),
        (TimeoutError("timed out"), "connect_timeout"),
        (OSError("[SSL: CERTIFICATE_VERIFY_FAILED]"), "cannot_connect_ssl"),
        (BAD_LOGIN, "invalid_auth"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_errors(hass, error, expected):
    result = await _user(hass, side_effect=error)

    assert result["errors"] == {"base": expected}


async def test_reauth_stores_new_password(hass, entry):
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    with patch(CLIENT) as client:
        client.return_value.get_system_info.side_effect = BAD_LOGIN
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "admin", "password": "wrong"}
        )
        assert result["errors"] == {"base": "invalid_auth"}
        assert entry.data["password"] == "old"

        client.return_value.get_system_info.side_effect = None
        client.return_value.get_system_info.return_value = INFO
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "admin", "password": "new"}
        )
        await hass.async_block_till_done()

    assert result["reason"] == "reauth_successful"
    assert entry.data == DATA | {"password": "new", "device_unique_id": "abc"}


async def _reconfigure(hass, entry, info=INFO, **changes):
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    with patch(CLIENT) as client:
        client.return_value.get_system_info.return_value = info
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"url": "https://fw", "username": "admin", "verify_ssl": False} | changes,
        )
        await hass.async_block_till_done()
    return result, client


async def test_reconfigure_url_keeps_password(hass, entry):
    result, client = await _reconfigure(hass, entry, url="https://new:8443/index.php")

    assert result["reason"] == "reconfigure_successful"
    assert entry.data["url"] == "https://new:8443"
    assert entry.data["password"] == "old"
    assert client.call_args.args[:3] == ("https://new:8443", "admin", "old")


async def test_reconfigure_keeps_entity_ids_when_the_netgate_id_changed(hass, entry):
    result, _ = await _reconfigure(hass, entry, INFO | {"netgate_device_id": "changed"})

    assert result["reason"] == "reconfigure_successful"
    assert entry.data["device_unique_id"] == "abc"


async def test_reconfigure_rejects_another_configured_firewall(hass, entry):
    MockConfigEntry(domain=DOMAIN, version=2, unique_id="other").add_to_hass(hass)

    result, _ = await _reconfigure(hass, entry, INFO | {"netgate_device_id": "other"})

    assert result["reason"] == "already_configured"


async def _options(hass, entry, **data):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(result["flow_id"], data)


async def test_disabling_the_tracker_keeps_the_selected_devices(hass, entry):
    await _options(hass, entry, device_tracker_enabled=False)

    assert entry.options["device_tracker_enabled"] is False
    assert entry.options["devices"] == ["aa:aa:aa:aa:aa:aa"]


@pytest.mark.parametrize("arp", [{"return_value": []}, {"side_effect": OSError("x")}])
async def test_selected_devices_survive_an_unavailable_arp_table(hass, entry, arp):
    with patch(CLIENT) as client:
        client.return_value.get_arp_table.configure_mock(**arp)
        result = await _options(hass, entry, device_tracker_enabled=True)
        assert result["step_id"] == "device_tracker"
        await hass.config_entries.options.async_configure(
            result["flow_id"], {"devices": ["aa:aa:aa:aa:aa:aa"]}
        )

    assert entry.options["devices"] == ["aa:aa:aa:aa:aa:aa"]
