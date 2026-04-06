from pathlib import Path

from alembic.config import Config

from alembic import command


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    cfg = Config(str(root / "alembic.ini"))
    command.upgrade(cfg, "head")


if __name__ == "__main__":
    main()
