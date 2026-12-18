"""Main capture code of Otero-V2X."""

import sys

from capture.connection import connect, enable_sync_mode, restore_settings
from capture.vehicle import setup_traffic_manager, spawn_vehicle

HOST = "127.0.0.1"
PORT = 2000
TIMEOUT_S = 10.0
TICK_HZ = 20
NUM_TICKS = 200
VEHICLE_ID = "vehicle.audi.a2" 
SPAWN_INDEX = 10
TM_PORT = 8000
SEED= 7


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
    spawn_point = None
    vehicle = None

    try:
        tm = setup_traffic_manager(client, TM_PORT, SEED)
        
        # Get Transform spawn point
        spawn_point = carla_map.get_spawn_points()[SPAWN_INDEX]

        # Get vehicle and set autopilot mode
        vehicle = spawn_vehicle(world, VEHICLE_ID, spawn_point)
        vehicle.set_autopilot(True, tm.get_port())

        print(f"Vehicle ID: {VEHICLE_ID}\nType_ID: {vehicle.type_id}\n")

        for tick in range(NUM_TICKS):
            frame = world.tick()
            if tick % TICK_HZ == 0:
                veh_transform = vehicle.get_transform()
                x = veh_transform.location.x
                y = veh_transform.location.y
                print(f"Progress --> Tick: {tick} - Frame: {frame} / X: {x} / Y: {y}")
        print("Simulation finished.")
    except KeyboardInterrupt:
        print("Simulation interrupted by the user.")
    finally:
        if vehicle is not None:
            vehicle.destroy()
        else:
            sys.exit("Unable to spawn vehicle. Is ID correct? Is the spawn point free?")
        if tm is not None:
            tm.set_synchronous_mode(False)
        else:
            sys.exit(f"Unable to set the Traffic Manager on port: {TM_PORT}.")

        restore_settings(world, original_settings)
        print("Settings restored.")


if __name__ == "__main__":
    main()
