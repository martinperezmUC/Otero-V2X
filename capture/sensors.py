"""Sensors related functions."""

import queue

import carla

from capture.config import CameraConfig, PoseConfig, SensorConfig
from capture.vehicle import Ego

SENSOR_BLUEPRINTS = {
    "rgb": "sensor.camera.rgb",
    "depth": "sensor.camera.depth",
    "semantic": "sensor.camera.semantic_segmentation",
}


def spawn_sensor(
    world: carla.World, vehicle: carla.Vehicle, config: SensorConfig
) -> carla.Sensor:
    """Spawn a sensor attached to a vehicle.

    Args:
        world: CARLA world representation.
        vehicle: Vehicle the sensor is attached to.
        config: Sensor parameters.

    Returns:
        Newly spawned sensor.
    """
    sensor_bp = world.get_blueprint_library().find(SENSOR_BLUEPRINTS[config.type])

    if isinstance(config, CameraConfig):
        set_camera_attributes(sensor_bp, config)

    sensor_transform = to_transform(config.pose)
    sensor = world.spawn_actor(sensor_bp, sensor_transform, attach_to=vehicle)
    return sensor


def spawn_sensors(world: carla.World, ego: Ego) -> None:
    """Spawn the sensors of an ego vehicle and start receiving their data.

    Each sensor is added to the ego as soon as it exists, so that it can be
    destroyed if a later one fails.

    Args:
        world: CARLA world representation.
        ego: Ego vehicle; its sensors and queues are filled in.
    """
    for sensor_config in ego.config.sensors:
        sensor = spawn_sensor(world, ego.vehicle, sensor_config)
        ego.sensors.append(sensor)

        image_queue = queue.Queue()
        ego.queues[sensor_config.id] = image_queue
        sensor.listen(image_queue.put)


def set_camera_attributes(
    blueprint: carla.ActorBlueprint, config: CameraConfig
) -> None:
    """Set the image size and field of view of a camera blueprint.

    Args:
        blueprint: Camera blueprint to modify.
        config: Camera parameters.
    """
    blueprint.set_attribute("image_size_x", str(config.width))
    blueprint.set_attribute("image_size_y", str(config.height))
    blueprint.set_attribute("fov", str(config.fov))


def wait_for_image(image_queue: queue.Queue, frame: int, timeout: float) -> carla.Image:
    """Wait for the image of a given frame, discarding any other.

    Args:
        image_queue: Queue filled by the camera callback.
        frame: Simulation frame the image must belong to.
        timeout: Seconds to wait for each image.

    Returns:
        Image captured at the given frame.

    Raises:
        queue.Empty: If no image arrives before the timeout.
    """
    image = image_queue.get(timeout=timeout)

    while image.frame != frame:
        image = image_queue.get(timeout=timeout)

    return image


def to_transform(pose: PoseConfig) -> carla.Transform:
    """Convert a configured pose to a CARLA transform.

    Args:
        pose: Sensor pose relative to the ego vehicle.

    Returns:
        Equivalent CARLA transform.
    """
    location = carla.Location(pose.x, pose.y, pose.z)
    rotation = carla.Rotation(roll=pose.roll, pitch=pose.pitch, yaw=pose.yaw)

    return carla.Transform(location, rotation)
