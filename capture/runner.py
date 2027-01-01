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
from capture.sensors import spawn_rgb_camera, to_transform, wait_for_image
from capture.vehicle import setup_traffic_manager, spawn_vehicle

VEHICLE_ID_PATTERN = "vehicle.*"
SENSORS_ID_PATTERN = "sensor.*"

DATASET_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S"
RGB_DIR_NAME = "rgb"


def run_capture(config: Config, config_path: pathlib.Path) -> None:
    """Run a complete capture and clean up the server at the end.

    Args:
        config: Capture configuration.
        config_path: Path of the configuration file, copied to the dataset.
    """
    ego = config.egos[0]
    camera_config = ego.sensors[0]

    client, world, carla_map = open_world(config.server)

    spawn_points = carla_map.get_spawn_points()
    check_spawn_index(ego, spawn_points, carla_map.name)

    original_settings = enable_sync_mode(world, config.simulation.tick_hz)

    tm = None
    vehicle = None
    camera = None

    try:
        world.reset_all_traffic_lights()
        tm = setup_traffic_manager(client, config.server.tm_port, config.seed)

        # Get Transform spawn point
        spawn_point = spawn_points[ego.spawn_index]

        # Get vehicle and set autopilot mode
        vehicle = spawn_vehicle(world, ego.blueprint, spawn_point)
        if vehicle is None:
            sys.exit(
                f"Cannot spawn a vehicle. Point {ego.spawn_index} may be occupied."
            )
        vehicle.set_autopilot(True, tm.get_port())

        print(f"Vehicle ID: {vehicle.id}\nType_ID: {vehicle.type_id}\n")

        # Create an RGB Camera
        camera_transform = to_transform(camera_config.pose)
        camera = spawn_rgb_camera(
            world,
            vehicle,
            camera_config.width,
            camera_config.height,
            camera_config.fov,
            camera_transform,
        )
        image_queue = queue.Queue()
        camera.listen(image_queue.put)

        dataset_dir = create_dataset_dir(config_path)
        capture_ticks(world, vehicle, image_queue, dataset_dir, config)

        print("Simulation finished.")

    except KeyboardInterrupt:
        print("Simulation interrupted by the user.")
    except queue.Empty:
        sys.exit("Timeout reached while expecting new RGB frames.")
    finally:
        if camera is not None:
            camera.stop()
            camera.destroy()
        if vehicle is not None:
            vehicle.destroy()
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


def create_dataset_dir(config_path: pathlib.Path) -> pathlib.Path:
    """Create the folders of a new dataset and copy the configuration file.

    Args:
        config_path: Path of the configuration file used.

    Returns:
        Path of the dataset folder.
    """
    dataset_name = datetime.datetime.now().strftime(DATASET_NAME_FORMAT)
    dataset_dir = pathlib.Path("outputs") / "datasets" / dataset_name
    rgb_dir = dataset_dir / RGB_DIR_NAME
    rgb_dir.mkdir(parents=True)
    shutil.copy(config_path, dataset_dir / "config.yaml")

    return dataset_dir


def capture_ticks(
    world: carla.World,
    vehicle: carla.Vehicle,
    image_queue: queue.Queue,
    dataset_dir: pathlib.Path,
    config: Config,
) -> None:
    """Advance the simulation and save the image of each tick.

    Args:
        world: CARLA world in synchronous mode.
        vehicle: Ego vehicle, used to show the progress.
        image_queue: Queue filled by the camera callback.
        dataset_dir: Path of the dataset folder.
        config: Capture configuration.

    Raises:
        queue.Empty: If an image does not arrive before the timeout.
    """
    for tick in range(config.simulation.num_ticks):
        frame = world.tick()
        rgb_image = wait_for_image(image_queue, frame, config.server.sensor_timeout_s)

        if tick % config.simulation.tick_hz == 0:
            veh_transform = vehicle.get_transform()
            x = veh_transform.location.x
            y = veh_transform.location.y
            print(
                f"Progress --> Tick: {tick} - Frame: {frame} / X: {x} / Y: {y} / Image frame: {rgb_image.frame}"
            )

        # Save image to disk
        image_name = f"{tick:08d}.png"
        rgb_image.save_to_disk(str(dataset_dir / RGB_DIR_NAME / image_name))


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
