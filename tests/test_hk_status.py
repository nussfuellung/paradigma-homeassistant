"""Heating circuit status tables and Home Assistant options reload."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.paradigma.const import CONF_CONTROLLER, DOMAIN, HK_STATUS_TABLES
from custom_components.paradigma.sensor import SENSOR_DEFINITIONS, ParadigmaSensor


@pytest.mark.parametrize(
    ("raw", "th_3000", "th_2833"),
    [
        (0, "off", "off"),
        (1, "outdoor_limit", "heating"),
        (2, "room_limit", "push"),
        (3, "buffer_block", "hold"),
        (4, "dhw_priority", "blocked"),
        (5, "5", "startup"),
        (6, "frost", "frost"),
        (7, "solar_excess", "screed"),
        (8, "preheat", "cooling_excess"),
        (9, "normal", "manual"),
        (10, "comfort", "emergency"),
        (11, "reduced", "not_installed"),
        (12, "12", "cooling_active"),
        (16, "station_dhw", "16"),
        (17, "screed", "17"),
        (25, "control_system", "25"),
        (123, "123", "123"),
        (None, None, None),
        (0x7FFF, None, None),
        (0x8000, None, None),
        (0xFFFF, None, None),
        (0xFFFFFFFF, None, None),
    ],
)
def test_hk_status(raw, th_3000, th_2833):
    """Decode the same register using each profile, including unknown values."""
    definition = next(s for s in SENSOR_DEFINITIONS if s[0] == "status_hk1")
    entry = SimpleNamespace(entry_id="test", data={})
    for profile, expected in (("th_3000", th_3000), ("th_2833", th_2833)):
        coordinator = SimpleNamespace(
            data={"1_holding_36": raw}, hk_status_table=HK_STATUS_TABLES[profile]
        )
        assert ParadigmaSensor(coordinator, entry, definition).native_value == expected


@pytest.mark.parametrize(
    "filename", ["strings.json", "translations/en.json", "translations/de.json"]
)
def test_hk_translations(filename):
    path = Path(__file__).parents[1] / "custom_components" / DOMAIN / filename
    translations = json.loads(path.read_text(encoding="utf-8"))
    label = translations["config"]["step"]["user"]["data"][CONF_CONTROLLER]
    assert label and label == translations["options"]["step"]["init"]["data"][CONF_CONTROLLER]
    for key in ("status_hk1", "status_hk2"):
        states = translations["entity"]["sensor"][key]["state"]
        for table in HK_STATUS_TABLES.values():
            assert all(states[value] for value in table.values())
        if filename == "translations/de.json":
            assert states["heating"] == "Heizbetrieb"
            assert states["hold"] == "Vorhaltezeit"


@pytest.fixture
def modbus():
    """Simulate HK1 = 1 and HK2 = 3 at the Modbus client boundary."""
    def read_holding(address, count, device_id):
        value = {36: 1, 37: 3}.get(address, 0)
        return Mock(registers=[value] * count, isError=lambda: False)

    with patch("custom_components.paradigma.hub.ModbusTcpClient") as factory:
        client = factory.return_value
        client.connected = True
        client.read_holding_registers.side_effect = read_holding
        client.read_input_registers.return_value = Mock(registers=[200], isError=lambda: False)
        client.read_coils.return_value = Mock(bits=[False], isError=lambda: False)
        yield client


@pytest.mark.parametrize(
    ("selection", "expected"),
    [({}, "outdoor_limit"), ({CONF_CONTROLLER: "SystaSmartC II"}, "heating")],
)
async def test_controller_setup(hass, enable_custom_integrations, modbus, selection, expected):
    """Apply the optional controller selection on the first read."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], user_input={"host": "192.0.2.1", **selection}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_status_hk1"
    )
    assert hass.states.get(entity_id).state == expected


async def test_controller_reload(hass, enable_custom_integrations, modbus):
    """Changing controllers updates the same device and both heating circuits."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"name": "Paradigma", "host": "192.0.2.1", "port": 502, "hk2_installed": True},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    ids = [
        registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_status_hk{n}")
        for n in (1, 2)
    ]
    device_id = registry.async_get(ids[0]).device_id

    def check(model, hk1, hk2):
        assert dr.async_get(hass).async_get(device_id).model == model
        assert [hass.states.get(key).state for key in ids] == [hk1, hk2]
        reads = modbus.read_holding_registers.call_args_list
        for address in (36, 37):
            assert reads.count(call(address=address, count=1, device_id=1)) == 1
        modbus.reset_mock()

    check("Paradigma Heizungsregler", "outdoor_limit", "buffer_block")
    for model, hk1, hk2 in (
        ("SystaSmartC II", "heating", "hold"),
        ("SystaSmartC", "heating", "hold"),
        ("Compact C", "outdoor_limit", "buffer_block"),
        ("SystaComfort II", "outdoor_limit", "buffer_block"),
    ):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            flow["flow_id"], user_input={CONF_CONTROLLER: model}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        modbus.close.assert_called_once()
        check(model, hk1, hk2)
