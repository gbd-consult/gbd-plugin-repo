"""Run real application startup against isolated local databases and storage."""

import os
import subprocess
import sys
from pathlib import Path

# Startup coordinates workers through a lock file at a fixed path (see
# repo/__init__.py). In production each container boot gets a fresh /tmp, so
# every simulated boot below must start from a clean slate too.
REPO_INIT_LOCK = Path("/tmp/repo_init.lock")

WORKER_IMPORT_CODE = (
    "import os\n"
    "start_file = os.environ['START_FILE']\n"
    "while not os.path.exists(start_file):\n"
    "    pass\n"
    "import repo\n"
)


def start_app(database, storage, assertions):
    # Simulate a fresh container boot: production containers get a clean
    # /tmp on every start, so no stale lock from an earlier boot should
    # carry over here.
    REPO_INIT_LOCK.unlink(missing_ok=True)
    env = dict(
        os.environ,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{database}",
        GBD_PLUGIN_PATH=str(storage / "dl"),
        GBD_ICON_PATH=str(storage / "icons"),
        FLASK_DEBUG="0",
        SENTRY_TELEMETRY="0",
    )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from pathlib import Path\n"
            "from repo import app, db\n"
            "from repo.models import User\n"
            "from repo.helpers import su_exists\n"
            'assert Path(app.config["GBD_PLUGIN_PATH"]).is_dir()\n'
            'assert Path(app.config["GBD_ICON_PATH"]).is_dir()\n'
            + assertions,
        ],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_fresh_startup_and_restart_preserve_existing_superuser(tmp_path):
    database = tmp_path / "plugin.db"
    storage = tmp_path / "storage"
    start_app(
        database,
        storage,
        'assert su_exists()\n'
        'user = User.query.one()\n'
        'assert user.name == "admin" and user.check_password("admin")\n'
        'user.name = "existing-superuser"\n'
        'user.set_password("changed-password")\n'
        'db.session.commit()\n',
    )
    (storage / "dl" / "existing.zip").write_bytes(b"existing plugin")
    start_app(
        database,
        storage,
        'assert su_exists()\n'
        'user = User.query.one()\n'
        'assert user.name == "existing-superuser"\n'
        'assert user.check_password("changed-password")\n',
    )
    assert (storage / "dl" / "existing.zip").read_bytes() == b"existing plugin"
    (storage / "icons").rmdir()
    start_app(database, storage, 'assert User.query.count() == 1\n')
    start_app(
        database,
        tmp_path / "new-storage",
        'assert User.query.count() == 1\n',
    )


def test_startup_creates_superuser_when_existing_database_has_none(tmp_path):
    database = tmp_path / "plugin.db"
    storage = tmp_path / "storage"
    start_app(
        database,
        storage,
        'user = User.query.one()\n'
        'user.name = "regular-user"\n'
        'user.superuser = False\n'
        'db.session.commit()\n'
        'assert not su_exists()\n',
    )
    assertions = (
        'assert su_exists()\n'
        'assert User.query.count() == 2\n'
        'assert User.query.filter_by(superuser=True).count() == 1\n'
        'assert User.query.filter_by(name="regular-user").one().superuser is False\n'
    )
    start_app(database, storage, assertions)
    start_app(database, storage, assertions)


def test_concurrent_startup_against_fresh_database_does_not_crash(tmp_path):
    """Gunicorn boots several worker processes that import the app at once.

    Against a brand new database, every worker runs `db.create_all()` and
    the superuser bootstrap concurrently. Initialization must coordinate
    across workers so only one of them creates the tables/superuser and the
    others simply find the database already initialized, instead of
    crashing with "table ... already exists" or inserting duplicate
    superusers.
    """
    database = tmp_path / "plugin.db"
    storage = tmp_path / "storage"
    start_file = tmp_path / "start"
    worker_count = 6

    env = dict(
        os.environ,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{database}",
        GBD_PLUGIN_PATH=str(storage / "dl"),
        GBD_ICON_PATH=str(storage / "icons"),
        FLASK_DEBUG="0",
        SENTRY_TELEMETRY="0",
        START_FILE=str(start_file),
    )

    # Launch every worker before signalling them to start importing the app,
    # so they all race to initialize the database at the same time.
    workers = [
        subprocess.Popen(
            [sys.executable, "-c", WORKER_IMPORT_CODE],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(worker_count)
    ]
    start_file.touch()

    failures = []
    for worker in workers:
        _, stderr = worker.communicate(timeout=30)
        if worker.returncode != 0:
            failures.append(stderr)
    assert not failures, "\n---\n".join(failures)

    # Once every worker has booted, the database must be initialized exactly
    # once: a single admin superuser, not one per worker that won the race.
    start_app(
        database,
        storage,
        'assert su_exists()\n'
        'assert User.query.count() == 1\n'
        'user = User.query.one()\n'
        'assert user.name == "admin" and user.check_password("admin")\n',
    )
