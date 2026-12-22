"""Create missing Docker MySQL credentials without changing existing secrets."""
import secrets
from pathlib import Path

from dotenv import dotenv_values


def prepare(path: Path) -> None:
    settings = dotenv_values(path)
    keys = ("MYSQL_ROOT_PASSWORD", "MYSQL_PASSWORD")
    for key in keys:
        if key in settings and not settings[key]:
            raise SystemExit(f"Fill or remove the empty {key} line in .env and retry.")
    missing = [key for key in keys if key not in settings]
    if missing:
        with path.open("a", encoding="utf-8") as env:
            for key in missing:
                env.write(f"\n{key}={secrets.token_urlsafe(32)}\n")
    print(f"MySQL credentials ready. Generated {len(missing)} new passwords.")


if __name__ == "__main__":
    prepare(Path(__file__).resolve().parents[1] / ".env")
