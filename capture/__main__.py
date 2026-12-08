"""Main capture code of Otero-V2X."""

import sys

from capture.connection import connect

HOST = "127.0.0.1"
PORT = 2000
TIMEOUT_S = 10.0
TICK_HZ = 20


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


if __name__ == "__main__":
    main()
