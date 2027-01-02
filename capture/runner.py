"""Capture process: connection, preparation, tick loop and cleanup."""

import datetime
import pathlib
import queue
import shutil
import sys

import carla

from capture.config import Config, EgoConfig, ServerConfig
from capture.connection import (
    connect,
    enable_sync_mode,
    get_actor_ids,
    restore_settings,
)
from capture.sensors import spawn_sensors, wait_for_image
from capture.vehicle import Ego, setup_traffic_manager, spawn_vehicle

VEHICLE_ID_PATTERN = "vehicle.*"
SENSORS_ID_PATTERN = "sensor.*"

DATASET_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S"


def run_capture(config: Config, config_path: pathlib.Path) -> None:
    """Run a complete capture and clean up the server at the end.

    Args:
        config: Capture configuration.
        config_path: Path of the configuration file, copied to the dataset.
    """

    client, world, carla_map = open_world(config.server)

    spawn_points = carla_map.get_spawn_points()

    for ego_config in config.egos:
        check_spawn_index(ego_config, spawn_points, carla_map.name)

    original_settings = enable_sync_mode(world, config.simulation.tick_hz)

    tm = None
    egos = []

    try:
        tm = setup_traffic_manager(client, config.server.tm_port, config.seed)
        world.reset_all_traffic_lights()

        for ego_config in config.egos:
            # Get Transform spawn point
            spawn_point = spawn_points[ego_config.spawn_index]

            # Get vehicle
            vehicle = spawn_vehicle(world, ego_config.blueprint, spawn_point)
            if vehicle is None:
                sys.exit(
                    f"Cannot spawn ego {ego_config.id}. Point {ego_config.spawn_index} may be occupied."
                )

            # Build ego entity
            ego = Ego(ego_config, vehicle)
            egos.append(ego)

            vehicle.set_autopilot(True, tm.get_port())

            spawn_sensors(world, ego)

            print(f"Vehicle ID: {vehicle.id}\nType_ID: {vehicle.type_id}\n")

        warm_up(world, egos, config)
        dataset_dir = create_dataset_dir(config_path, config.egos)
        capture_ticks(world, egos, dataset_dir, config)

        print("Simulation finished.")

    except KeyboardInterrupt:
        print("Simulation interrupted by the user.")
    except queue.Empty:
        sys.exit("Timeout reached while expecting a sensor image.")
    finally:
        for ego in egos:
            ego.destroy()
        if tm is not None:
            tm.set_synchronous_mode(False)
        restore_settings(world, original_settings)
        print("Settings restored.")

    print_active_actors(world)


def open_world(server: ServerConfig) -> tuple[carla.Client, carla.World, carla.Map]:
    """Connect to the CARLA server and show its versions and map.

    Exits the program if the server cannot be reached.

    Args:
        server: Connection parameters.

    Returns:
        Client, world and map of the server.
    """
    client = connect(server.host, server.port, server.timeout_s)
    try:
        world = client.get_world()
        server_version = client.get_server_version()
        client_version = client.get_client_version()
        carla_map = world.get_map()
    except RuntimeError as e:
        sys.exit(
            f"Cannot reach CARLA server at {server.host}:{server.port}. Is it running? {e}"
        )

    print(f"CARLA client: {client_version}")
    print(f"CARLA server: {server_version}")
    print(f"Current map: {carla_map.name}")

    if server_version != client_version:
        print("Warning: Client and server versions do not match.")

    return client, world, carla_map


def check_spawn_index(
    ego: EgoConfig, spawn_points: list[carla.Transform], map_name: str
) -> None:
    """Exit the program if the spawn index of an ego is not in the map.

    Args:
        ego: Ego vehicle parameters.
        spawn_points: Spawn points of the map.
        map_name: Name of the map, used in the error message.
    """
    if ego.spawn_index >= len(spawn_points):
        sys.exit(
            f"Error: ego {ego.id}: spawn_index must be between 0 and {len(spawn_points) - 1} in {map_name}, got {ego.spawn_index}"
        )


def create_dataset_dir(
    config_path: pathlib.Path, egos_config: list[EgoConfig]
) -> pathlib.Path:
    """Create the folders of a new dataset and copy the configuration file.

    Args:
        config_path: Path of the configuration file used.
        egos_config: Ego vehicles parameters; each of their sensors gets a folder.

    Returns:
        Path of the dataset folder.
    """
    dataset_name = datetime.datetime.now().strftime(DATASET_NAME_FORMAT)
    dataset_dir = pathlib.Path("outputs") / "datasets" / dataset_name
    for ego_config in egos_config:
        for sensor_config in ego_config.sensors:
            sensor_dir = dataset_dir / ego_config.id / sensor_config.id
            sensor_dir.mkdir(parents=True)
    shutil.copy(config_path, dataset_dir / "config.yaml")

    return dataset_dir


def warm_up(world: carla.World, egos: list[Ego], config: Config) -> None:
    """Advance the simulation without saving anything.

    Lets the vehicles land and settle after spawning. The images of each tick
    are taken out of the queues and discarded.

    Args:
        world: CARLA world in synchronous mode.
        egos: Ego vehicles; the queues of their sensors are emptied.
        config: Capture configuration.

    Raises:
        queue.Empty: If an image does not arrive before the timeout.
    """
    for _ in range(config.simulation.warmup_ticks):
        frame = world.tick()
        for ego in egos:
            for image_queue in ego.queues.values():
                wait_for_image(image_queue, frame, config.server.sensor_timeout_s)
    print(f"Warm-up finished after {config.simulation.warmup_ticks} ticks")


def capture_ticks(
    world: carla.World,
    egos: list[Ego],
    dataset_dir: pathlib.Path,
    config: Config,
) -> None:
    """Advance the simulation and save the images of each tick.

    Args:
        world: CARLA world in synchronous mode.
        egos: Ego vehicles to capture.
        dataset_dir: Path of the dataset folder.
        config: Capture configuration.

    Raises:
        queue.Empty: If an image does not arrive before the timeout.
    """
    for tick in range(config.simulation.num_ticks):
        frame = world.tick()
        for ego in egos:
            save_images(
                ego,
                dataset_dir / ego.config.id,
                tick,
                frame,
                config.server.sensor_timeout_s,
            )

        if tick % config.simulation.tick_hz == 0:
            print_progress(egos, tick, frame)


def save_images(
    ego: Ego, ego_dir: pathlib.Path, tick: int, frame: int, timeout: float
) -> None:
    """Wait for the images of an ego vehicle in a tick and save them.

    Args:
        ego: Ego vehicle whose sensors are read.
        ego_dir: Dataset folder of the ego vehicle.
        tick: Tick number, used as the file name.
        frame: Simulation frame the images must belong to.
        timeout: Seconds to wait for each image.

    Raises:
        queue.Empty: If an image does not arrive before the timeout.
    """
    for sensor_id, image_queue in ego.queues.items():
        image = wait_for_image(image_queue, frame, timeout)

        # Save image to disk
        image_name = f"{tick:08d}.png"
        image.save_to_disk(str(ego_dir / sensor_id / image_name))


def print_progress(egos: list[Ego], tick: int, frame: int) -> None:
    """Show the current tick and the position of each ego vehicle.

    Args:
        egos: Ego vehicles to show.
        tick: Current tick number.
        frame: Current simulation frame.
    """
    print(f"Progress --> Tick: {tick} - Frame: {frame}")
    for ego in egos:
        veh_transform = ego.vehicle.get_transform()
        x = veh_transform.location.x
        y = veh_transform.location.y
        print(
            f"Ego {ego.config.id}: vehicle ID {ego.vehicle.id}, {ego.vehicle.type_id} - X: {x} / Y: {y}"
        )


def print_active_actors(world: carla.World) -> None:
    """Show the vehicles and sensors that are still in the server.

    Must be called with the original settings restored: it waits for a tick
    that the server makes on its own.

    Args:
        world: CARLA world to query.
    """
    # Wait for the update of the client
    world.wait_for_tick()

    # Check active vehicles and sensors
    active_vehicles = get_actor_ids(world, VEHICLE_ID_PATTERN)
    print(f"Active vehicle IDs: {active_vehicles}")

    active_sensors = get_actor_ids(world, SENSORS_ID_PATTERN)
    print(f"Active sensor IDs: {active_sensors}")
