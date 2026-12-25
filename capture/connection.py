"""Connection related functions."""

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


def enable_sync_mode(world: carla.World, tick_hz: int) -> carla.WorldSettings:
    """Enable synchronous mode in CARLA server with a fixed time step.

    Args:
        world: CARLA world representation.
        tick_hz: Simulation steps per simulated second.

    Returns:
        Original settings before enabling synchronous mode.
    """

    original_settings = world.get_settings()
    new_settings = world.get_settings()

    new_settings.synchronous_mode = True
    new_settings.fixed_delta_seconds = 1 / tick_hz

    world.apply_settings(new_settings)

    return original_settings


def restore_settings(
    world: carla.World, original_settings: carla.WorldSettings
) -> None:
    """Restore CARLA world settings to a previous state.

    Args:
        world: CARLA world representation.
        original_settings: Original or previous settings to be restored.
    """

    world.apply_settings(original_settings)


def get_actor_ids(world: carla.World, pattern: str) -> list[int]:
    """Get the IDs of the active actors that match a pattern.

    Args:
        world: CARLA world to query.
        pattern: Blueprint ID pattern, such as "vehicle.*".

    Returns:
        IDs of the matching actors.
    """
    actors = world.get_actors().filter(pattern)
    return [actor.id for actor in actors]
