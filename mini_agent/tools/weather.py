from __future__ import annotations

from typing import Any

from mini_agent.types import SessionState

from .base import (
    BaseTool,
    ToolResult,
    ToolSpec,
    ToolValidationError,
    optional_string,
    required_string,
)


MOCK_WEATHER: dict[str, dict[str, Any]] = {
    "beijing": {
        "location": "Beijing",
        "condition": "light rain",
        "temperature_c": 18,
        "humidity": 72,
    },
    "shanghai": {
        "location": "Shanghai",
        "condition": "cloudy",
        "temperature_c": 23,
        "humidity": 66,
    },
    "shenzhen": {
        "location": "Shenzhen",
        "condition": "sunny",
        "temperature_c": 28,
        "humidity": 61,
    },
    "hangzhou": {
        "location": "Hangzhou",
        "condition": "overcast",
        "temperature_c": 21,
        "humidity": 70,
    },
}


class WeatherTool(BaseTool):
    """Returns deterministic mock weather data."""

    spec = ToolSpec(
        name="weather",
        description="Return mock weather for a location.",
        parameters={
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "date": {"type": "string"},
                "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
            },
            "required": ["location"],
        },
    )

    def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
        unit = (optional_string(arguments, "unit", "celsius") or "celsius").lower()
        if unit in {"c"}:
            unit = "celsius"
        if unit in {"f"}:
            unit = "fahrenheit"
        if unit not in {"celsius", "fahrenheit"}:
            raise ToolValidationError("unit must be celsius or fahrenheit")

        return {
            "location": required_string(arguments, "location"),
            "date": optional_string(arguments, "date", "today") or "today",
            "unit": unit,
        }

    def _run(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        del session
        requested_location = arguments["location"]
        unit = arguments["unit"]
        weather = dict(
            MOCK_WEATHER.get(
                requested_location.lower(),
                {
                    "location": requested_location,
                    "condition": "cloudy",
                    "temperature_c": 22,
                    "humidity": 60,
                },
            )
        )
        temperature_c = weather["temperature_c"]
        if unit == "fahrenheit":
            temperature = round(temperature_c * 9 / 5 + 32, 1)
            unit_label = "F"
        else:
            temperature = temperature_c
            unit_label = "C"

        data = {
            "location": weather["location"],
            "date": arguments["date"],
            "condition": weather["condition"],
            "temperature": temperature,
            "unit": unit_label,
            "humidity": weather["humidity"],
            "source": "mock",
        }
        return self.success(
            content=(
                f"{data['location']} weather is {data['condition']}, "
                f"{data['temperature']}{data['unit']}."
            ),
            data=data,
        )

