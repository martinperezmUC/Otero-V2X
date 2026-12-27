"""Capture configuration: structure and loading."""

import pathlib
import dataclasses
from ruamel.yaml import YAML


@dataclasses.dataclass(frozen=True)
class ServerConfig:
    """Connection parameters of the CARLA server.

    Attributes:
        host: IP address of the server.
        port: Port of the server.
        tm_port: Port of the Traffic Manager.
        timeout_s: Seconds to wait for each server response.
        sensor_timeout_s: Seconds to wait for each sensor reading.
    """

    host: str
    port: int
    tm_port: int
    timeout_s: float
    sensor_timeout_s: float


@dataclasses.dataclass(frozen=True)
class SimulationConfig:
    """Time step and duration of the simulation.

    Attributes:
        tick_hz: Simulation steps per simulated second.
        num_ticks: Number of steps to capture.
    """

    tick_hz: int
    num_ticks: int


@dataclasses.dataclass(frozen=True)
class VehicleConfig:
    """Ego vehicle parameters.

    Attributes:
        blueprint: Blueprint ID of the vehicle.
        spawn_index: Index in the list of spawn points of the map.
    """

    blueprint: str
    spawn_index: int


@dataclasses.dataclass(frozen=True)
class CameraConfig:
    """RGB camera parameters; the position is relative to the vehicle.

    Attributes:
        width: Image width in pixels.
        height: Image height in pixels.
        fov: Horizontal field of view in degrees.
        x: Forward offset in meters.
        y: Offset to the right in meters.
        z: Upward offset in meters.
    """

    width: int
    height: int
    fov: float
    x: float
    y: float
    z: float


@dataclasses.dataclass(frozen=True)
class Config:
    """Complete configuration of a capture.

    Attributes:
        seed: Seed for reproducibility.
        server: Connection parameters.
        simulation: Time step and duration.
        vehicle: Ego vehicle parameters.
        camera: RGB camera parameters.
    """

    seed: int
    server: ServerConfig
    simulation: SimulationConfig
    vehicle: VehicleConfig
    camera: CameraConfig


def load_config(path: pathlib.Path) -> Config:
    """Load a capture configuration from a YAML file.

    Args:
        path: Path of the YAML file.

    Returns:
        Capture configuration.
    """

    reader = YAML(typ="safe")
    data = reader.load(path)

    server_config = ServerConfig(**data["server"])
    simulation_config = SimulationConfig(**data["simulation"])
    vehicle_config = VehicleConfig(**data["vehicle"])
    camera_config = CameraConfig(**data["camera"])

    return Config(
        data["seed"], server_config, simulation_config, vehicle_config, camera_config
    )
