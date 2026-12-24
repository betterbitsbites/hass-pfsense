"""Device tracker."""

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pfsense import detach_device, get_device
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

    assert client.deleted_arp_entries == [IP]
    assert hass.states.get("test_domain.test_object").state == "home"


async def test_device_info_uses_no_deprecated_fields(hass, add_entity, client):
    created = []

    def create(entry, coordinator):
        created.append(
            PfSenseScannerEntity(hass, entry, coordinator, True, MAC, "Acme")
        )
        return created[0]

    await add_entity(create, _data(expires=1199))

    info = created[0].device_info
    assert info["manufacturer"] == "Acme"
    assert not {"default_name", "default_manufacturer"} & set(info)
    if "via_device_id" in DeviceInfo.__annotations__:
        assert "via_device" not in info


async def test_device_of_another_integration_keeps_its_name(
    hass, add_entity, client, device_registry
):
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    device_registry.async_get_or_create(
        config_entry_id=other.entry_id,
        connections={("mac", MAC)},
        name="Printer",
        manufacturer="Real vendor",
    )
    await add_entity(_scanner(hass), _data(expires=1199))

    device = next(
        device
        for device in dr.async_entries_for_config_entry(device_registry, other.entry_id)
    )
    assert (device.name, device.manufacturer) == ("Printer", "Real vendor")


async def test_arp_entry_is_deleted_once_per_successful_poll(hass, add_entity, client):
    coordinator = await add_entity(_scanner(hass), _data(expires=1199))

    coordinator.async_set_updated_data(_data(expires=1199) | {"update_time": 2000})
    await hass.async_block_till_done()
    assert client.deleted_arp_entries == [IP, IP]

    # e.g. wrong password: must not cause more login attempts
    coordinator.async_set_update_error(OSError("down"))
    await hass.async_block_till_done()
    assert client.deleted_arp_entries == [IP, IP]


async def test_detaching_keeps_the_device_of_another_integration(hass, device_registry):
    entries = [MockConfigEntry(domain=domain) for domain in ("pfsense", "other")]
    for entry in entries:
        entry.add_to_hass(hass)
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, connections={("mac", MAC)}
        )
    ours, other = entries

    device = get_device(hass, ours, connection=("mac", MAC))
    detach_device(hass, ours, device.id)

    def count(entry):
        return len(dr.async_entries_for_config_entry(device_registry, entry.entry_id))

    assert (count(ours), count(other)) == (0, 1)
