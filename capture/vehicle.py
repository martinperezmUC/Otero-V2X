"""Vehicle related functions."""

import carla

ROLE_NAME_ATTR_KEY = "role_name"
ROLE_NAME_ATTR_VAL = "hero"


def setup_traffic_manager(
    client: carla.Client, port: int, seed: int
) -> carla.TrafficManager:
    """
    Create a synchronous CARLA Traffic Manager with a seed.

    Args:
        client: An existing CARLA client.
        port: Traffic Manager port.
        seed: Seed for reproducibility.

    Returns:
        Newly created Traffic Manager.
    """

    # Create a synchronous TM
    tm = client.get_trafficmanager(port)
    tm.set_synchronous_mode(True)
    tm.set_random_device_seed(seed)

    return tm


def spawn_vehicle(
    world: carla.World, blueprint_id: str, spawn_point: carla.Transform
) -> carla.Vehicle | None:
    """
    Spawn a vehicle on a position from the current world.

    Args:
        world: World in which the new vehicle will spawn.
        blueprint_id: ID of the model used by the new vehicle.
        spawn_point: Position in which to spawn inside the world.

    Returns:
        Newly spawned vehicle. None if the spawn point was occupied.
    """

    # Get actor blueprint
    ego_veh_bp = world.get_blueprint_library().find(blueprint_id)
    ego_veh_bp.set_attribute(ROLE_NAME_ATTR_KEY, ROLE_NAME_ATTR_VAL)

    # Spawn actor
    ego_veh = world.try_spawn_actor(ego_veh_bp, spawn_point)

    return ego_veh


def get_world_vehicles_ids(world: carla.World) -> list[int]:
    """
    Get all the IDs from active vehicles in the world.

    Args:
        world: CARLA world to query.

    Returns:
        List with the ID's of active vehicles.
    """

    vehicles = world.get_actors().filter("vehicle.*")
    return [vehicle.id for vehicle in vehicles]
