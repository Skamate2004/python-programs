import asyncio

from app.services.probe import simulate_device_probe


def test_simulate_device_probe() -> None:
    result = asyncio.run(simulate_device_probe("demo-device"))

    assert result == {
        "device_id": "demo-device",
        "reachable": True,
        "simulated": True,
    }