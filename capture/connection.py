"""Connection related methods."""

import carla


def connect(host: str, port: int, timeout: float) -> carla.Client:
    """Create a CARLA client with a timeout; does not contact the server.

    Args:
        host: IP address of CARLA server.
        port: Port of CARLA server.
        timeout: Seconds to wait for each server response.

    Returns:
        CARLA client configured to work with a specific CARLA server.
    """

    # Create client with default working threads
    client = carla.Client(host=host, port=port)
    client.set_timeout(timeout)

    return client
