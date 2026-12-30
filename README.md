# Otero-V2X

Otero-V2X is an application designed to automate the dataset generation process with CARLA.

## Requirements
- Linux x86_64 (tested on Fedora Workstation 45).
- uv (it fetches Python 3.12 automatically; no system install needed).
- CARLA 0.9.16 (UE4) server, downloaded separately; it must match the client version.

## Installation
```bash
git clone git@github.com:martinperezmUC/Otero-V2X.git
cd Otero-V2X
uv sync
```

## Usage
Start the CARLA server first, then run from the repository root:
```bash
uv run python -m capture configs/default.yaml
```
Images are saved to `outputs/datasets/<date-time>/rgb/`.

## License
- MIT, see LICENSE.

