"""Config flow, options, reauth, reconfigure, migration."""
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.digitales_register.const import DOMAIN

from .conftest import entry_data


async def test_user_flow_short_school_name(hass, fake_api):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "meineschule", "username": "eltern.kind", "password": "secret"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "child"
    # name suggested from the profile
    schema_defaults = {str(k): k.default() for k in result["data_schema"].schema if hasattr(k, "default") and callable(k.default)}
    assert schema_defaults["child_name"] == "Kind Maria"
    assert schema_defaults["student_id"] == "4000"  # found automatically
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"child_name": "Kind", "student_id": "4000"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["base_url"] == "https://meineschule.digitalesregister.it/v2"
    assert result["options"]["child_name"] == "Kind"
    assert result["options"]["student_id"] == "4000"
    assert result["result"].unique_id == "https://meineschule.digitalesregister.it/v2|eltern.kind"


async def test_invalid_student_id(hass, fake_api):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "meineschule", "username": "x", "password": "secret"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"child_name": "Kind", "student_id": "ab"})
    assert result["errors"] == {"student_id": "invalid_student_id"}


async def test_invalid_auth(hass, fake_api):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "meineschule", "username": "x", "password": "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_duplicate_login_aborts(hass, fake_api):
    data, options = entry_data()
    # an old (≤0.9) entry with a per-child unique id
    MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4, unique_id="old|4000").add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "meineschule", "username": "Eltern.Kind", "password": "secret"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_migration_v3_to_v4(hass, fake_api):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=3,
        data={
            "base_url": "https://meineschule.digitalesregister.it/v2",
            "username": "eltern.kind",
            "password": "secret",
            "child_name": "Kind",
            "student_id": "4000",
            "handle_messages": True,
            "switch_child": False,
            "scan_interval": 15,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.version == 4
    assert set(entry.data) == {"base_url", "username", "password"}
    assert entry.options["scan_interval"] == 15
    assert entry.options["child_name"] == "Kind"
    assert entry.runtime_data.update_interval.total_seconds() in (15 * 60, 60 * 60)


async def test_options_flow_renames_entry(hass, fake_api):
    data, options = entry_data()
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4, title="Digitales Register – Kind")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "child_name": "Mia",
            "student_id": "4000",
            "scan_interval": 20,
            "night_interval": 90,
            "night_start": 21,
            "night_end": 6,
            "quiet_without_lessons": False,
            "exam_reminder_days": 3,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.title == "Digitales Register – Mia"
    assert entry.options["scan_interval"] == 20
    assert entry.runtime_data.child_name == "Mia"


async def test_reauth(hass, fake_api):
    data, options = entry_data()
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": "neu"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == "neu"


async def test_reconfigure(hass, fake_api):
    data, options = entry_data()
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4, unique_id="x")
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "meran2", "username": "eltern.kind", "password": "neu"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["base_url"] == "https://meran2.digitalesregister.it/v2"


async def test_student_id_filled_in_on_setup(hass, fake_api):
    data, options = entry_data(student_id="")
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.options["student_id"] == "4000"
    assert entry.runtime_data.student_id == "4000"
