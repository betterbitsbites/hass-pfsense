"""Setup, migration and polling of the config entry."""

from unittest.mock import patch
import xmlrpc.client

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pfsense import PfSenseData
from custom_components.pfsense.const import DOMAIN

DATA = {"url": "https://fw", "username": "admin", "password": "x"}
BAD_LOGIN = xmlrpc.client.Fault(
    1, "Authentication failed: Invalid username or password"
)
CLIENT = "custom_components.pfsense.pfSenseClient"
STATE = {
    "system_info": {"hostname": "fw", "domain": "lan", "netgate_device_id": "abc"},
    "host_firmware_version": {"platform": "x", "firmware": {"version": "2.9.2"}},
}


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    pass


def _entry(hass, **kwargs):
    entry = MockConfigEntry(domain=DOMAIN, **{"version": 2, "data": DATA} | kwargs)
    entry.add_to_hass(hass)
    return entry


async def test_wrong_password_asks_for_a_new_one_after_a_single_login(hass):
    entry = _entry(hass, options={"device_tracker_enabled": True})
    with patch(CLIENT) as client:
        client.return_value.get_system_info.side_effect = BAD_LOGIN
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # pfSense locks out the address after a few failed logins
    assert client.return_value.get_system_info.call_count == 1
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_failed_starts_leave_no_update_listeners(hass):
    entry = _entry(hass)
    with patch(CLIENT) as client:
        client.return_value.get_system_info.side_effect = OSError("down")
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.update_listeners == []


async def test_outage_is_logged_once(hass, caplog, freezer):
    entry = _entry(hass)
    with (
        patch(CLIENT),
        patch.object(PfSenseData, "update"),
        patch.object(PfSenseData, "state", STATE),
        patch("custom_components.pfsense.PLATFORMS", ["device_tracker"]),
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
        PfSenseData.update.side_effect = OSError("down")
        for _ in range(3):
            await coordinator.async_refresh()

    assert entry.state is ConfigEntryState.LOADED
    assert sum(r.levelname == "ERROR" for r in caplog.records) == 1


@pytest.mark.parametrize("insecure", [True, False])
async def test_migrate_version_1(hass, insecure):
    entry = _entry(hass, version=1, data=DATA | {"tls_insecure": insecure})
    with patch("custom_components.pfsense.async_setup_entry", return_value=True):
        await hass.config_entries.async_setup(entry.entry_id)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 2
    assert entry.data == DATA | {"verify_ssl": not insecure}


@pytest.mark.parametrize(
    ("result", "minutes", "checks"),
    [
        ({"return_value": {"base": {"version": "2.9.2"}}}, 59, 1),
        ({"return_value": {"base": {"version": "2.9.2"}}}, 61, 2),
        # pfSense does not cache failed checks and would ask Netgate each time
        ({"return_value": {"base": {"pkg_version_error": "x"}}}, 14, 1),
        ({"return_value": {"base": {"pkg_version_error": "x"}}}, 16, 2),
        ({"side_effect": OSError("timed out")}, 14, 1),
        ({"side_effect": OSError("timed out")}, 16, 2),
    ],
)
def test_firmware_check_is_throttled(result, minutes, checks):
    with patch(CLIENT) as client, patch(
        "custom_components.pfsense.time.monotonic"
    ) as clock:
        client.get_firmware_update_info.configure_mock(**result)
        data = PfSenseData(client, None, None)
        clock.return_value = 1000
        data._refresh_firmware_update_info()
        clock.return_value = 1000 + minutes * 60
        data._refresh_firmware_update_info()

    assert client.get_firmware_update_info.call_count == checks
