"""Main capture code of Otero-V2X."""

import argparse
import datetime
import pathlib
import queue
import shutil
import sys

import carla

from capture.config import ConfigError, load_config
from capture.connection import (
    connect,
    enable_sync_mode,
    get_actor_ids,
    restore_settings,
)
from capture.sensors import spawn_rgb_camera, wait_for_image
from capture.vehicle import setup_traffic_manager, spawn_vehicle

VEHICLE_ID_PATTERN = "vehicle.*"
SENSORS_ID_PATTERN = "sensor.*"

DATASET_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S"


def main() -> None:
    """Run a capture with the configuration file given on the command line."""

    args = parse_args()
    try:
        config = load_config(args.config_path)
    except ConfigError as e:
        sys.exit(f"Error: {e}")

    ego = config.egos[0]
    camera_config = ego.sensors[0]

    client = connect(config.server.host, config.server.port, config.server.timeout_s)
    try:
        world = client.get_world()
        server_version = client.get_server_version()
        client_version = client.get_client_version()
        carla_map = world.get_map()
    except RuntimeError as e:
        sys.exit(
            f"Cannot reach CARLA server at {config.server.host}:{config.server.port}. Is it running? {e}"
        )

    print(f"CARLA client: {client_version}")
    print(f"CARLA server: {server_version}")
    print(f"Current map: {carla_map.name}")

    if server_version != client_version:
        print("Warning: Client and server versions do not match.")

    spawn_points = carla_map.get_spawn_points()
    if ego.spawn_index >= len(spawn_points):
        sys.exit(
            f"Error: ego {ego.id}: spawn_index must be between 0 and {len(spawn_points) - 1} in {carla_map.name}, got {ego.spawn_index}"
        )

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

        # Get a camera attached to the vehicle
        rgb_trans = carla.Transform(
            carla.Location(
                camera_config.pose.x, camera_config.pose.y, camera_config.pose.z
            ),
            carla.Rotation(
                roll=camera_config.pose.roll,
                pitch=camera_config.pose.pitch,
                yaw=camera_config.pose.yaw,
            ),
        )
        camera = spawn_rgb_camera(
            world,
            vehicle,
            camera_config.width,
            camera_config.height,
            camera_config.fov,
            rgb_trans,
        )
        rgb_queue = queue.Queue()
        camera.listen(rgb_queue.put)

        # Create destination folder
        dataset_name = datetime.datetime.now().strftime(DATASET_NAME_FORMAT)
        dataset_dir = pathlib.Path("outputs") / "datasets" / dataset_name
        rgb_dir = dataset_dir / "rgb"
        rgb_dir.mkdir(parents=True)
        shutil.copy(args.config_path, dataset_dir / "config.yaml")

        for tick in range(config.simulation.num_ticks):
            frame = world.tick()
            rgb_image = wait_for_image(rgb_queue, frame, config.server.sensor_timeout_s)

            if tick % config.simulation.tick_hz == 0:
                veh_transform = vehicle.get_transform()
                x = veh_transform.location.x
                y = veh_transform.location.y
                print(
                    f"Progress --> Tick: {tick} - Frame: {frame} / X: {x} / Y: {y} / Image frame: {rgb_image.frame}"
                )

            # Save image to disk
            image_name = f"{tick:08d}.png"
            rgb_image.save_to_disk(str(rgb_dir / image_name))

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

    # Wait for the update of the client
    world.wait_for_tick()

    # Check active vehicles and sensors
    active_vehicles = get_actor_ids(world, VEHICLE_ID_PATTERN)
    print(f"Active vehicle IDs: {active_vehicles}")

    active_sensors = get_actor_ids(world, SENSORS_ID_PATTERN)
    print(f"Active sensor IDs: {active_sensors}")


def parse_args() -> argparse.Namespace:
    """Read the command-line arguments.

    Returns:
        Parsed arguments, with the configuration file path in `config_path`.
    """
    parser = argparse.ArgumentParser(
        prog="python -m capture", description="Capture a dataset with CARLA."
    )
    parser.add_argument(
        "config_path", type=pathlib.Path, help="Path of the YAML configuration file."
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
