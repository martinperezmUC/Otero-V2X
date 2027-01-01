"""Entry point of the capture: arguments and configuration."""

import argparse
import pathlib
import sys

from capture.config import ConfigError, load_config
from capture.runner import run_capture


def main() -> None:
    """Run a capture with the configuration file given on the command line."""

    args = parse_args()
    try:
        config = load_config(args.config_path)
    except ConfigError as e:
        sys.exit(f"Error: {e}")

    run_capture(config, args.config_path)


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
