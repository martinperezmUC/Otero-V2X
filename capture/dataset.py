"""Dataset files: folders, metadata and sensor data."""

import datetime
import json
import pathlib
import shutil

from capture.config import CameraConfig, EgoConfig, SensorConfig
from capture.sensors import to_transform, wait_for_image
from capture.vehicle import Ego

DATASET_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S"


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


def describe_sensor(config: SensorConfig) -> dict:
    """Describe where a sensor is mounted and, for cameras, how it projects.

    Args:
        config: Sensor parameters.

    Returns:
        4x4 matrix that converts points from sensor to ego axes and, only for
        cameras, the intrinsic parameters.
    """
    description = {}
    description["sensor_to_ego_matrix"] = to_transform(config.pose).get_matrix()
    if isinstance(config, CameraConfig):
        description["intrinsics"] = config.intrinsics()

    return description


def write_metadata(
    dataset_dir: pathlib.Path,
    egos_config: list[EgoConfig],
    map_name: str,
    carla_version: str,
) -> None:
    """Write the metadata file of a dataset.

    Args:
        dataset_dir: Path of the dataset folder.
        egos_config: Ego vehicles parameters, with their sensors.
        map_name: Name of the map.
        carla_version: Version of the CARLA server.
    """
    egos = {}
    for ego_config in egos_config:
        sensors = {}
        for sensor_config in ego_config.sensors:
            sensors[sensor_config.id] = describe_sensor(sensor_config)
        egos[ego_config.id] = sensors

    metadata = {"map": map_name, "carla_version": carla_version, "egos": egos}

    text = json.dumps(metadata, indent=2)
    metadata_path = dataset_dir / "metadata.json"
    metadata_path.write_text(text + "\n")
