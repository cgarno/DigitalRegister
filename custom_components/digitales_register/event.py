"""Event entities: the integration's bus events as entities.

Each entity shows the last event of its kind (with the event data as
attributes). In the automation editor they can be used as a state trigger
without knowing the event names. The bus events stay unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    EVENT_ABSENCE,
    EVENT_EXAM_REMINDER,
    EVENT_GRADE,
    EVENT_HOMEWORK,
    EVENT_MESSAGE,
    EVENT_OBSERVATION,
    EVENT_SCHEDULE_CHANGE,
)
from .coordinator import DigitalesRegisterCoordinator

SCHEDULE_CHANGE_TYPES = [
    "cancelled",
    "added",
    "substitution",
    "subject_changed",
    "room_changed",
    "changed",
]

# Attributes are stored in the recorder: drop the raw API objects and the
# fields that repeat the device.
_SKIP_ATTRIBUTES = {"raw", "entry_id", "child_name", "student_id", "before", "after"}
_MAX_TEXT = 500


@dataclass(frozen=True)
class RegisterEventDescription:
    key: str
    bus_event: str
    icon: str
    event_types: list[str]
    type_field: str | None = None  # data field that selects the event type


DESCRIPTIONS = (
    RegisterEventDescription("message_event", EVENT_MESSAGE, "mdi:email-alert-outline", ["new"]),
    RegisterEventDescription("grade_event", EVENT_GRADE, "mdi:star-circle-outline", ["new"]),
    RegisterEventDescription("observation_event", EVENT_OBSERVATION, "mdi:comment-text-outline", ["new"]),
    RegisterEventDescription("homework_event", EVENT_HOMEWORK, "mdi:notebook-edit-outline", ["new"]),
    RegisterEventDescription("exam_reminder_event", EVENT_EXAM_REMINDER, "mdi:file-document-alert-outline", ["reminder"]),
    RegisterEventDescription("absence_event", EVENT_ABSENCE, "mdi:account-clock-outline", ["new"]),
    RegisterEventDescription(
        "schedule_change_event",
        EVENT_SCHEDULE_CHANGE,
        "mdi:calendar-sync-outline",
        SCHEDULE_CHANGE_TYPES,
        type_field="change",
    ),
)


def event_attributes(data: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in data.items():
        if key in _SKIP_ATTRIBUTES or key.startswith("_"):
            continue
        if isinstance(value, str) and len(value) > _MAX_TEXT:
            value = value[:_MAX_TEXT] + "…"
        result[key] = value
    return result


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: DigitalesRegisterCoordinator = entry.runtime_data
    async_add_entities(RegisterEvent(coordinator, entry.entry_id, d) for d in DESCRIPTIONS)


class RegisterEvent(EventEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: DigitalesRegisterCoordinator,
        entry_id: str,
        description: RegisterEventDescription,
    ) -> None:
        self._coordinator = coordinator
        self._description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_translation_key = description.key
        self._attr_icon = description.icon
        self._attr_event_types = list(description.event_types)
        self._attr_device_info = coordinator.device_info

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._coordinator.async_add_event_listener(self._handle))

    @callback
    def _handle(self, bus_event: str, data: dict[str, Any]) -> None:
        description = self._description
        if bus_event != description.bus_event:
            return
        event_type = description.event_types[0]
        if description.type_field:
            candidate = str(data.get(description.type_field) or "")
            event_type = candidate if candidate in description.event_types else "changed"
        self._trigger_event(event_type, event_attributes(data))
        self.async_write_ha_state()
