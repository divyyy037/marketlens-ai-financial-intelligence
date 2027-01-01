"""Run the scheduled refresh without a console and retain diagnostic output."""

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / "data/history"
    folder.mkdir(parents=True, exist_ok=True)
    python = str(Path(sys.executable).with_name("python.exe"))
    with (folder / "daily.log").open("a", encoding="utf-8") as log:

        def execute(*args, required=True):
            return subprocess.run(
                args,
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=required,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).returncode

        print(datetime.now(timezone.utc), "Starting scheduled refresh", file=log, flush=True)
        try:
            subprocess.run(
                [python, "-u", "scripts/refresh_news.py"],
                cwd=ROOT,
                timeout=600,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError) as error:
            print("News refresh failed, continuing financial refresh", error, file=log, flush=True)
        try:
            if execute("docker", "info", "--format", "{{.ServerVersion}}", required=False):
                execute("docker", "desktop", "start")
            execute(
                "docker",
                "compose",
                "up",
                "-d",
                "--no-build",
                "--no-recreate",
                "--wait",
                "--wait-timeout",
                "150",
                "mysql",
            )
            execute(python, "-u", "scripts/refresh_marketlens.py", "--apply")
            if execute(python, "-u", "scripts/train_loss.py", "--refresh", required=False):
                print("Loss screen refresh failed. Check report dates.", file=log)
        except (OSError, subprocess.CalledProcessError) as error:
            print(datetime.now(timezone.utc), "Failed", error, file=log)
            return 1
        print(datetime.now(timezone.utc), "Completed", file=log)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
