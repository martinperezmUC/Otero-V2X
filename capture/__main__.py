"""Main capture code of Otero-V2X."""

from importlib.metadata import version


def main() -> None:
    print(f"CARLA client: {version('carla')}")


if __name__ == "__main__":
    main()
