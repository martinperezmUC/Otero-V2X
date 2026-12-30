"""Capture configuration: structure and loading."""

import dataclasses
import pathlib

from ruamel.yaml import YAML, YAMLError

MIN_PORT = 1024
MAX_PORT = 65535
MIN_TICK_HZ = 10
MIN_FOV = 0.0
MAX_FOV = 180.0


class ConfigError(Exception):
    """Error in the capture configuration."""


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

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        if self.port < MIN_PORT or self.port > MAX_PORT:
            raise ConfigError(
                f"server.port must be between {MIN_PORT} and {MAX_PORT}, got {self.port}"
            )
        if self.tm_port < MIN_PORT or self.tm_port > MAX_PORT:
            raise ConfigError(
                f"server.tm_port must be between {MIN_PORT} and {MAX_PORT}, got {self.tm_port}"
            )
        if self.timeout_s <= 0.0:
            raise ConfigError(
                f"server.timeout_s must be greater than 0, got {self.timeout_s}"
            )
        if self.sensor_timeout_s <= 0.0:
            raise ConfigError(
                f"server.sensor_timeout_s must be greater than 0, got {self.sensor_timeout_s}"
            )


@dataclasses.dataclass(frozen=True)
class SimulationConfig:
    """Time step and duration of the simulation.

    Attributes:
        tick_hz: Simulation steps per simulated second.
        num_ticks: Number of steps to capture.
    """

    tick_hz: int
    num_ticks: int

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        if self.tick_hz < MIN_TICK_HZ:
            raise ConfigError(
                f"simulation.tick_hz must be at least {MIN_TICK_HZ}, got {self.tick_hz}"
            )
        if self.num_ticks <= 0:
            raise ConfigError(
                f"simulation.num_ticks must be greater than 0, got {self.num_ticks}"
            )


@dataclasses.dataclass(frozen=True)
class VehicleConfig:
    """Ego vehicle parameters.

    Attributes:
        blueprint: Blueprint ID of the vehicle.
        spawn_index: Index in the list of spawn points of the map.
    """

    blueprint: str
    spawn_index: int

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        if self.spawn_index < 0:
            raise ConfigError(
                f"vehicle.spawn_index must be 0 or greater, got {self.spawn_index}"
            )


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

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        if self.width <= 0:
            raise ConfigError(f"camera.width must be greater than 0, got {self.width}")
        if self.height <= 0:
            raise ConfigError(
                f"camera.height must be greater than 0, got {self.height}"
            )
        if self.fov <= MIN_FOV or self.fov >= MAX_FOV:
            raise ConfigError(
                f"camera.fov must be between {MIN_FOV} and {MAX_FOV} (exclusive), got {self.fov}"
            )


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

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        if self.seed < 0:
            raise ConfigError(f"seed must be 0 or greater, got {self.seed}")


def load_config(path: pathlib.Path) -> Config:
    """Load a capture configuration from a YAML file.

    Args:
        path: Path of the YAML file.

    Returns:
        Capture configuration.

    Raises:
        ConfigError: If the file cannot be read or its content is not valid.
    """
    reader = YAML(typ="safe")
    try:
        data = reader.load(path)
    except OSError as e:
        raise ConfigError(f"Cannot read configuration file: {e}") from e
    except YAMLError as e:
        raise ConfigError(f"Syntax error in {path}: {e}") from e

    if not isinstance(data, dict):
        raise ConfigError(f"{path} is empty or is not a list of sections")

    try:
        data["server"] = ServerConfig(**data["server"])
        data["simulation"] = SimulationConfig(**data["simulation"])
        data["vehicle"] = VehicleConfig(**data["vehicle"])
        data["camera"] = CameraConfig(**data["camera"])
        return Config(**data)
    except KeyError as e:
        raise ConfigError(f"Missing section in {path}: {e}") from e
    except TypeError as e:
        raise ConfigError(f"Missing, unknown or invalid key in {path}: {e}") from e
