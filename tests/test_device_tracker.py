"""Device tracker."""

from custom_components.pfsense.device_tracker import PfSenseScannerEntity

MAC = "52:54:00:aa:bb:01"
IP = "10.0.0.50"


def _scanner(hass):
    def create(entry, coordinator):
        return PfSenseScannerEntity(hass, entry, coordinator, True, MAC, None)

    return create


def _data(**arp):
    entry = {"hostname": "?", "ip-address": IP, "mac-address": MAC, "type": "ethernet"}
    return {
        "update_time": 1000,
        "arp_table": [entry | arp],
    }


async def test_static_arp_entry_is_kept(hass, add_entity, client):
    await add_entity(_scanner(hass), _data(permanent=True))

    assert client.deleted_arp_entries == []
    assert hass.states.get("test_domain.test_object").state == "home"


async def test_dynamic_arp_entry_is_deleted_to_detect_absence(hass, add_entity, client):
    await add_entity(_scanner(hass), _data(expires=1199))

    assert set(client.deleted_arp_entries) == {IP}
    assert hass.states.get("test_domain.test_object").state == "home"
