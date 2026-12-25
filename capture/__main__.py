"""Main capture code of Otero-V2X."""

import datetime
import pathlib
import queue
import sys

import carla

from capture.connection import (
    connect,
    enable_sync_mode,
    get_actor_ids,
    restore_settings,
)
from capture.sensors import spawn_rgb_camera, wait_for_image
from capture.vehicle import setup_traffic_manager, spawn_vehicle

HOST = "127.0.0.1"
PORT = 2000

TIMEOUT_S = 10.0
SENSOR_TIMEOUT_S = 5.0

TICK_HZ = 20
NUM_TICKS = 600

VEHICLE_ID = "vehicle.audi.a2"
VEHICLE_ID_PATTERN = "vehicle.*"
SENSORS_ID_PATTERN = "sensor.*"
SPAWN_INDEX = 10
TM_PORT = 8000
SEED = 7

RGB_WIDTH = 800
RGB_HEIGHT = 600
RGB_FOV = 90
RGB_X = 1.5
RGB_Y = 0.0
RGB_Z = 2.4

DATASET_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S"


def main() -> None:
    client = connect(HOST, PORT, TIMEOUT_S)
    try:
        world = client.get_world()
        server_version = client.get_server_version()
        client_version = client.get_client_version()
        carla_map = world.get_map()
    except RuntimeError as e:
        sys.exit(f"Cannot reach CARLA server at {HOST}:{PORT}. Is it running? {e}")

    print(f"CARLA client: {client_version}")
    print(f"CARLA server: {server_version}")
    print(f"Current map: {carla_map.name}")

    if server_version != client_version:
        print("Warning: Client and server versions do not match.")

    original_settings = enable_sync_mode(world, TICK_HZ)

    tm = None
    vehicle = None
    camera = None

    try:
        world.reset_all_traffic_lights()
        tm = setup_traffic_manager(client, TM_PORT, SEED)

        # Get Transform spawn point
        spawn_point = carla_map.get_spawn_points()[SPAWN_INDEX]

        # Get vehicle and set autopilot mode
        vehicle = spawn_vehicle(world, VEHICLE_ID, spawn_point)
        if vehicle is None:
            sys.exit(f"Cannot spawn a vehicle. Point {SPAWN_INDEX} may be occupied.")
        vehicle.set_autopilot(True, tm.get_port())

        print(f"Vehicle ID: {vehicle.id}\nType_ID: {vehicle.type_id}\n")

        # Get a camera attached to the vehicle
        rgb_trans = carla.Transform(carla.Location(RGB_X, RGB_Y, RGB_Z))
        camera = spawn_rgb_camera(
            world, vehicle, RGB_WIDTH, RGB_HEIGHT, RGB_FOV, rgb_trans
        )
        rgb_queue = queue.Queue()
        camera.listen(rgb_queue.put)

        # Create destination folder
        dataset_name = datetime.datetime.now().strftime(DATASET_NAME_FORMAT)
        rgb_dir = pathlib.Path("outputs") / "datasets" / dataset_name / "rgb"
        rgb_dir.mkdir(parents=True)

        for tick in range(NUM_TICKS):
            frame = world.tick()
            rgb_image = wait_for_image(rgb_queue, frame, SENSOR_TIMEOUT_S)

            if tick % TICK_HZ == 0:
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


if __name__ == "__main__":
    main()
