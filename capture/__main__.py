"""Main capture code of Otero-V2X."""

import sys

from capture.connection import connect, enable_sync_mode, restore_settings

HOST = "127.0.0.1"
PORT = 2000
TIMEOUT_S = 10.0
TICK_HZ = 20
NUM_TICKS = 200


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

    try:
        for tick in range(NUM_TICKS):
            frame = world.tick()
            if tick % TICK_HZ == 0:
                print(f"Progress --> Tick: {tick} - Frame: {frame}")
        print("Simulation finished.")
    except KeyboardInterrupt:
        print("Simulation interrupted by the user.")
    finally:
        restore_settings(world, original_settings)
        print("Settings restored.")


if __name__ == "__main__":
    main()
