"""Vehicle related functions."""

import dataclasses
import queue

import carla

from capture.config import EgoConfig

ROLE_NAME_ATTR_KEY = "role_name"
ROLE_NAME_ATTR_VAL = "hero"


@dataclasses.dataclass
class Ego:
    """Ego vehicle in the simulation, with its sensors.

    Attributes:
        config: Ego vehicle parameters.
        vehicle: Vehicle in the CARLA server.
        sensors: Sensors attached to the vehicle.
        queues: Queue that receives the data of each sensor, by sensor ID.
    """

    config: EgoConfig
    vehicle: carla.Vehicle
    sensors: list[carla.Sensor] = dataclasses.field(default_factory=list)
    queues: dict[str, queue.Queue] = dataclasses.field(default_factory=dict)

    def destroy(self) -> None:
        """Destroy the sensors and the vehicle in the CARLA server."""
        for sensor in self.sensors:
            sensor.stop()
            sensor.destroy()

        self.vehicle.destroy()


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
