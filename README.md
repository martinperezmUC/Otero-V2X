# Otero-V2X

Otero-V2X is an application designed to automate the dataset generation process with CARLA.

## Requirements
- Linux x86_64 (tested on Fedora Workstation 45 and LMDE 7).
- uv (it fetches Python 3.12 automatically; no system install needed).
- CARLA 0.9.16 (UE4) server, downloaded separately; it must match the client version.

## Installation
```bash
git clone https://github.com/martinperezmUC/Otero-V2X.git
cd Otero-V2X
uv sync
```

## Usage
Start the CARLA server first, then run from the repository root:
```bash
uv run python -m capture configs/default.yaml
```
To change the capture, copy `configs/default.yaml`, edit the copy and pass its path instead. Errors in the file are reported before connecting to CARLA.

Each run creates a new folder:
```
outputs/datasets/<date-time>/
├── config.yaml     # copy of the configuration used
├── metadata.json   # map, CARLA version and sensor calibration
└── <ego>/<sensor>/ # one PNG per tick
```
For each sensor, `metadata.json` contains:
- `sensor_to_ego_matrix`: 4x4 matrix that converts points from sensor to ego axes.
- `intrinsics` (cameras only): focal length and image center, in pixels.

Axes follow CARLA: x forward, y right, z up, in meters. OpenCV uses different camera axes (x right, y down, z forward), so convert the points before projecting them.

## License
- MIT, see LICENSE.
