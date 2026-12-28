"""Map Signum Manager property names to velbusaio channel updates."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from velbusaio.bus.manager import channel_remap
from velbusaio.channels import ButtonCounter, Channel, Dimmer
from velbusaio.channels.dimmer import normalize_brightness_percent
from velbusaio.command_registry import MODULE_DIRECTORY

if TYPE_CHECKING:
    from velbusaio.module import Module

CHANNEL_REMAPS = channel_remap.CHANNEL_REMAPS
remap_channel_number = channel_remap.remap_channel_number

_TYPE_NAME_OVERRIDES: dict[str, str] = {
    "VMBDMI_R": "VMBDMI-R",
}

_NAME_TO_CODE: dict[str, int] = {name: code for code, name in MODULE_DIRECTORY.items()}

_LED_INBOUND = {
    "On": "on",
    "Off": "off",
    "Slow": "slow",
    "Fast": "fast",
    "VeryFast": "fast",
}

_MODE_MAP = {
    "Safe": "safe",
    "Comfort": "comfort",
    "Day": "day",
    "Night": "night",
    "CoolSafe": "safe",
    "CoolComfort": "comfort",
    "CoolDay": "day",
    "CoolNight": "night",
    "HeatSafe": "safe",
    "HeatComfort": "comfort",
    "HeatDay": "day",
    "HeatNight": "night",
}

_TEMPERATURE_MODE_BYTE: dict[int, str] = {
    0x00: "safe",
    0x10: "night",
    0x20: "day",
    0x40: "comfort",
    0x80: "safe",
    0x90: "night",
    0xA0: "day",
    0xC0: "comfort",
}


def _signum_property(properties: dict[str, Any], name: str) -> Any | None:
    """Return a Signum property value (PascalCase or camelCase key)."""
    if name in properties:
        return properties[name]
    lowered = name.lower()
    for key, value in properties.items():
        if isinstance(key, str) and key.lower() == lowered:
            return value
    return None


def _as_float(value: Any) -> float:
    """Coerce a Signum numeric property to float."""
    return float(value)


def manager_module_type_to_code(name: str) -> int:
    """Resolve a Signum moduleType string to a velbus type code."""
    normalized = _TYPE_NAME_OVERRIDES.get(name, name.replace("_", "-"))
    code = _NAME_TO_CODE.get(normalized)
    if code is None:
        raise ValueError(f"Unknown Signum module type {name!r}")
    return code


def parse_build_number(build: int | str) -> tuple[int, int]:
    """Split Signum buildNumber into firmware year and week."""
    text = f"{int(build):04d}" if isinstance(build, int) else build
    if len(text) < 4:
        text = text.zfill(4)
    return int(text[0:2]), int(text[2:4])


def _map_push_button_properties(
    properties: dict[str, Any], updates: dict[str, Any]
) -> None:
    """Map Signum push-button press/release properties onto update keys."""
    if properties.get("Released"):
        updates["closed"] = False
        updates["on"] = False
        updates["long"] = False
    if properties.get("LongPressed"):
        updates["closed"] = True
        updates["long"] = True
    if properties.get("Pressed") and not properties.get("LongPressed"):
        updates["closed"] = True
        updates["on"] = True


def _map_temperature_properties(
    properties: dict[str, Any], updates: dict[str, Any]
) -> None:
    """Map Signum temperature / climate properties onto update keys."""
    temperature = _signum_property(properties, "Temperature")
    if temperature is not None:
        updates["cur"] = _as_float(temperature)
    min_temp = _signum_property(properties, "MinTemperature")
    if min_temp is not None:
        updates["min"] = _as_float(min_temp)
    max_temp = _signum_property(properties, "MaxTemperature")
    if max_temp is not None:
        updates["max"] = _as_float(max_temp)
    target_temp = _signum_property(properties, "TargetTemperature")
    if target_temp is not None:
        updates["target"] = _as_float(target_temp)
    mode = _signum_property(properties, "TemperatureMode")
    if mode is not None:
        if isinstance(mode, str):
            updates["cmode"] = _MODE_MAP.get(mode, mode.lower())
        elif isinstance(mode, int):
            updates["cmode"] = _TEMPERATURE_MODE_BYTE.get(mode, str(mode))
        elif isinstance(mode, float):
            updates["cmode"] = _TEMPERATURE_MODE_BYTE.get(int(mode), str(mode))
    cooling = _signum_property(properties, "Cooling")
    if cooling is not None:
        updates["cool_mode"] = bool(cooling)
    heating = _signum_property(properties, "Heating")
    if heating is not None:
        updates["cool_mode"] = not bool(heating)
    if properties.get("HasThermostat"):
        updates["thermostat"] = True


def _map_counter_and_sensor_properties(
    properties: dict[str, Any], updates: dict[str, Any], channel: Channel
) -> None:
    """Map Signum counter and generic sensor properties."""
    if "TotalCounter" in properties:
        updates["counter"] = properties["TotalCounter"]
    if "ActualCounter" in properties:
        updates["pulses"] = properties["ActualCounter"]
    sensor_value = _signum_property(properties, "SensorValue")
    measured_value = _signum_property(properties, "MeasuredSensorValue")
    if sensor_value is not None:
        updates["cur"] = _as_float(sensor_value)
    elif measured_value is not None:
        updates["cur"] = _as_float(measured_value)
    if "Unit" in properties and isinstance(channel, ButtonCounter):
        updates["Unit"] = properties["Unit"]


def map_properties_to_update(
    channel: Channel,
    properties: dict[str, Any],
) -> dict[str, Any]:
    """Translate Signum channel properties to velbusaio update keys."""
    updates: dict[str, Any] = {}
    if "On" in properties:
        updates["on"] = bool(properties["On"])
    if "Brightness" in properties:
        if isinstance(channel, Dimmer):
            # Signum Manager already translates raw bus levels (including the
            # logarithmic curve for DALI and VMB4LEDPWM-20) into 0..100%.
            updates["state"] = normalize_brightness_percent(
                float(properties["Brightness"])
            )
        else:
            updates["state"] = properties["Brightness"]
    if "Position" in properties:
        updates["position"] = int(properties["Position"])
    for key, state in (("Up", 0x01), ("Down", 0x02), ("Halt", 0x00)):
        if properties.get(key):
            updates["state"] = state
    _map_push_button_properties(properties, updates)
    if "Led" in properties:
        led = properties["Led"]
        if isinstance(led, str):
            updates["led_state"] = _LED_INBOUND.get(led, led.lower())
        elif isinstance(led, bool):
            updates["led_state"] = "on" if led else "off"
    _map_temperature_properties(properties, updates)
    _map_counter_and_sensor_properties(properties, updates, channel)
    if "EdgeColorFeedback" in properties:
        updates.update(_edge_color_state(properties["EdgeColorFeedback"]))
    if "LedPwmColor" in properties:
        updates.update(_led_pwm_color_state(properties["LedPwmColor"]))
    return updates


def _led_pwm_color_state(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    key_map = {
        "Red": "red",
        "Green": "green",
        "Blue": "blue",
        "White": "white",
        "Brightness": "brightness",
    }
    out: dict[str, Any] = {}
    for signum_key, local_key in key_map.items():
        if signum_key in value:
            out[local_key] = int(value[signum_key])
    if "On" in value:
        out["is_on"] = bool(value["On"])
    elif out:
        rgb_max = max(out.get("red", 0), out.get("green", 0), out.get("blue", 0))
        out["is_on"] = rgb_max > 0 or out.get("white", 0) > 0
    return out


def led_pwm_color_update(updates: dict[str, Any]) -> dict[str, Any]:
    """Extract RGB(W) keys for logical LED PWM channels."""
    keys = ("red", "green", "blue", "white", "brightness", "is_on")
    return {k: updates[k] for k in keys if k in updates}


_SIGNUM_AMBIENT_TO_SPEC: dict[str, str] = {
    "EdgeColorBgBottom": "edge_ambient_bottom",
    "EdgeColorBgLeft": "edge_ambient_left",
    "EdgeColorBgTop": "edge_ambient_top",
    "EdgeColorBgRight": "edge_ambient_right",
}

# Signum ``PropertyDefinitions`` PSU names (``{PsuChannel}{metric}``) → module-spec keys.
_PSU_SIGNUM_CHANNEL_TO_SPEC: dict[str, str] = {
    "Psu1": "1",
    "Psu2": "2",
    "PsuOut": "out",
}
_PSU_SIGNUM_METRIC_TO_PREFIX: dict[str, str] = {
    "Amperage": "psu_current",
    "Voltage": "psu_voltage",
    "Wattage": "psu_power",
    "PctLoad": "psu_load",
}


def _map_psu_module_properties(
    properties: dict[str, Any], updates: dict[str, dict[str, Any]]
) -> None:
    """Map VMBPSUMNGR-20 Signum properties onto velbus PSU spec keys."""
    for signum_channel, spec_suffix in _PSU_SIGNUM_CHANNEL_TO_SPEC.items():
        for metric, spec_prefix in _PSU_SIGNUM_METRIC_TO_PREFIX.items():
            signum_key = f"{signum_channel}{metric}"
            if signum_key not in properties:
                continue
            spec_key = f"{spec_prefix}_{spec_suffix}"
            updates[spec_key] = {"cur": float(properties[signum_key])}


def _edge_color_state(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    out: dict[str, Any] = {}
    for key in ("red", "green", "blue", "brightness"):
        if key in value:
            out[key] = int(value[key])
    if out.get("brightness", 0) > 0 or any(
        out.get(c, 0) for c in ("red", "green", "blue")
    ):
        out["is_on"] = True
    else:
        out["is_on"] = False
    return out


def map_module_properties(module: Module, properties: dict[str, Any]) -> dict[str, Any]:
    """Map module-level Signum properties onto velbus property keys."""
    updates: dict[str, dict[str, Any]] = {}
    for signum_key, spec_key in _SIGNUM_AMBIENT_TO_SPEC.items():
        if signum_key in properties:
            mapped = _edge_color_state(properties[signum_key])
            if mapped:
                updates[spec_key] = mapped
    light_value = _signum_property(properties, "LightSensorValue")
    if light_value is not None:
        updates["light_value"] = {"cur": float(light_value)}
    if "Program" in properties:
        prog = properties["Program"]
        if isinstance(prog, str):
            updates["selected_program"] = {"selected_program_str": prog}
        else:
            updates["selected_program"] = {"selected_program": int(prog)}
    _map_psu_module_properties(properties, updates)
    return updates
