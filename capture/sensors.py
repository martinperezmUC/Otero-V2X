"""Sensors related functions."""

import queue

import carla

from capture.config import PoseConfig

CAMERA_BP = "sensor.camera.rgb"


def spawn_rgb_camera(
    world: carla.World,
    vehicle: carla.Vehicle,
    width: int,
    height: int,
    fov: float,
    transform: carla.Transform,
) -> carla.Sensor:
    """Spawn an RGB camera attached to a vehicle.

    Args:
        world: CARLA world representation.
        vehicle: Vehicle the camera is attached to.
        width: Image width in pixels.
        height: Image height in pixels.
        fov: Horizontal field of view in degrees.
        transform: Camera pose relative to the vehicle.

    Returns:
        Newly spawned camera.
    """

    camera_bp = world.get_blueprint_library().find(CAMERA_BP)
    camera_bp.set_attribute("image_size_x", str(width))
    camera_bp.set_attribute("image_size_y", str(height))
    camera_bp.set_attribute("fov", str(fov))

    camera = world.spawn_actor(camera_bp, transform, attach_to=vehicle)

    return camera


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
