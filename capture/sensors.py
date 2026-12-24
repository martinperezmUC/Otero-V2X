"""Sensors related functions."""

import carla

CAMERA_BP = "sensor.camera.rgb"


def spawn_rgb_camera(
    world: carla.World,
    vehicle: carla.Vehicle,
    width: int,
    height: int,
    fov: float,
    transform: carla.Transform,
) -> carla.Sensor:
    """
    Spwan an RGB camera attached to a vehicle.

    Args:
        world: CARLA world representation.
        vehicle: Vehicle within a CARLA simulation.
        width: Image width.
        height: Image height.
        fov: Camera FOV.
        transform: Relative position to vehicle.

    Returns:
        Newly spawned camera.
    """

    camera_bp = world.get_blueprint_library().find(CAMERA_BP)
    camera_bp.set_attribute("image_size_x", str(width))
    camera_bp.set_attribute("image_size_y", str(height))
    camera_bp.set_attribute("fov", str(fov))

    camera = world.spawn_actor(camera_bp, transform, attach_to=vehicle)

    return camera
