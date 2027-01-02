"""Capture configuration: structure and loading."""

import dataclasses
import math
import pathlib
import re

from ruamel.yaml import YAML, YAMLError

MIN_PORT = 1024
MAX_PORT = 65535
MIN_TICK_HZ = 10
MIN_FOV = 0.0
MAX_FOV = 180.0
ID_PATTERN = r"[a-z0-9_]+"


class ConfigError(Exception):
    """Error in the capture configuration."""


def check_id(owner: str, value: str) -> None:
    """Check that an ID can be used as a folder name.

    Args:
        owner: What the ID belongs to, such as "sensor-rgb".
        value: ID to check.

    Raises:
        ConfigError: If the ID is not a text or has other characters.
    """
    if not isinstance(value, str) or re.fullmatch(ID_PATTERN, value) is None:
        raise ConfigError(
            f"{owner} id must contain only lowercase letters, digits and _, got {value}"
        )


def check_unique(name: str, values: list) -> None:
    """Check that a list has no repeated values.

    Args:
        name: Name of the values, used in the error message.
        values: Values to check.

    Raises:
        ConfigError: If a value is repeated.
    """
    if len(values) != len(set(values)):
        raise ConfigError(f"{name} must be unique, got {values}")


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
        warmup_ticks: Number of steps simulated before the capture; not saved.
        num_ticks: Number of steps to capture.
    """

    tick_hz: int
    warmup_ticks: int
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
        if self.warmup_ticks < 0:
            raise ConfigError(
                f"simulation.warmup_ticks must be 0 or greater, got {self.warmup_ticks}"
            )
        if self.num_ticks <= 0:
            raise ConfigError(
                f"simulation.num_ticks must be greater than 0, got {self.num_ticks}"
            )


@dataclasses.dataclass(frozen=True)
class PoseConfig:
    """Sensor pose relative to the ego vehicle.

    Attributes:
        x: Forward offset in meters.
        y: Offset to the right in meters.
        z: Upward offset in meters.
        roll: Rotation around the forward axis in degrees.
        pitch: Rotation in degrees; positive looks up.
        yaw: Rotation in degrees; positive turns right.
    """

    x: float
    y: float
    z: float
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0


@dataclasses.dataclass(frozen=True)
class SensorConfig:
    """Parameters common to all sensors.

    Attributes:
        id: Sensor name, unique within its ego vehicle.
        type: Sensor type, one of the keys of `SENSOR_CLASSES`.
        pose: Sensor pose relative to the ego vehicle.
    """

    id: str
    type: str
    pose: PoseConfig

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If the ID is not valid.
        """
        check_id(f"sensor-{self.type}", self.id)


@dataclasses.dataclass(frozen=True)
class CameraConfig(SensorConfig):
    """Camera parameters.

    Attributes:
        width: Image width in pixels.
        height: Image height in pixels.
        fov: Horizontal field of view in degrees.
    """

    width: int
    height: int
    fov: float

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range.
        """
        super().__post_init__()
        if self.width <= 0:
            raise ConfigError(
                f"sensor {self.id}: width must be greater than 0, got {self.width}"
            )
        if self.height <= 0:
            raise ConfigError(
                f"sensor {self.id}: height must be greater than 0, got {self.height}"
            )
        if self.fov <= MIN_FOV or self.fov >= MAX_FOV:
            raise ConfigError(
                f"sensor {self.id}: fov must be between {MIN_FOV} and {MAX_FOV} (exclusive), got {self.fov}"
            )

    def intrinsics(self) -> dict[str, float]:
        """Get the intrinsic parameters of an ideal camera without distortion.

        They relate a point seen by the camera, in meters, to its pixel.

        Returns:
            Focal lengths and image center, in pixels.
        """
        focal_length = self.width / (2 * math.tan(math.radians(self.fov) / 2))
        intrinsics = {
            "focal_length_x_px": focal_length,
            "focal_length_y_px": focal_length,
            "image_center_x_px": self.width / 2,
            "image_center_y_px": self.height / 2,
        }
        return intrinsics


@dataclasses.dataclass(frozen=True)
class EgoConfig:
    """Ego vehicle parameters.

    Attributes:
        id: Ego vehicle name, unique within the capture.
        blueprint: Blueprint ID of the vehicle.
        spawn_index: Index in the list of spawn points of the map.
        sensors: Sensors attached to the vehicle.
    """

    id: str
    blueprint: str
    spawn_index: int
    sensors: list[SensorConfig]

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range or repeated.
        """
        check_id(f"ego-{self.blueprint}", self.id)
        if self.spawn_index < 0:
            raise ConfigError(
                f"ego {self.id}: spawn_index must be 0 or greater, got {self.spawn_index}"
            )
        check_unique(
            f"ego {self.id}: sensor ids", [sensor.id for sensor in self.sensors]
        )


@dataclasses.dataclass(frozen=True)
class Config:
    """Complete configuration of a capture.

    Attributes:
        seed: Seed for reproducibility.
        server: Connection parameters.
        simulation: Time step and duration.
        egos: Ego vehicles and their sensors.
    """

    seed: int
    server: ServerConfig
    simulation: SimulationConfig
    egos: list[EgoConfig]

    def __post_init__(self) -> None:
        """Check the field values.

        Raises:
            ConfigError: If a value is out of range or repeated.
        """
        if self.seed < 0:
            raise ConfigError(f"seed must be 0 or greater, got {self.seed}")

        if not self.egos:
            raise ConfigError("egos list must have at least one ego")

        check_unique("ego ids", [ego.id for ego in self.egos])
        check_unique("ego spawn_index values", [ego.spawn_index for ego in self.egos])


SENSOR_CLASSES = {"rgb": CameraConfig, "depth": CameraConfig, "semantic": CameraConfig}


def parse_sensor(data: dict) -> SensorConfig:
    """Build the configuration of a sensor according to its type.

    Args:
        data: Sensor keys read from the YAML file; not modified.

    Returns:
        Sensor configuration, of the class that matches its type.

    Raises:
        ConfigError: If the sensor type is unknown.
    """
    if data["type"] not in SENSOR_CLASSES:
        raise ConfigError(
            f"sensor {data['id']}: type must be one of {', '.join(SENSOR_CLASSES)}, got {data['type']}"
        )
    pose = PoseConfig(**data["pose"])
    sensor_class = SENSOR_CLASSES[data["type"]]
    sensor_data = {**data, "pose": pose}

    return sensor_class(**sensor_data)


def parse_ego(data: dict) -> EgoConfig:
    """Build the configuration of an ego vehicle and its sensors.

    Args:
        data: Ego vehicle keys read from the YAML file; not modified.

    Returns:
        Ego vehicle configuration.
    """
    sensor_list = [parse_sensor(sensor) for sensor in data["sensors"]]
    ego_data = {**data, "sensors": sensor_list}

    return EgoConfig(**ego_data)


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
        data["egos"] = [parse_ego(ego) for ego in data["egos"]]
        return Config(**data)
    except KeyError as e:
        raise ConfigError(f"Missing section or key in {path}: {e}") from e
    except TypeError as e:
        raise ConfigError(f"Missing, unknown or invalid key in {path}: {e}") from e
