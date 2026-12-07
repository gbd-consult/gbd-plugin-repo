"""A small Flask app to serve our QGIS Plugin Repository."""
import logging
import os

from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

from repo.rpc import HTTPAuthXMLRPCHandler

if os.getenv("SENTRY_TELEMETRY", "0") == "1":
    import sentry_sdk

    sentry_sdk.init(
        dsn="https://3a467080a00c1ddccced9359f9a1b9c9@sentry.gbd-consult.de/2",
        # Set traces_sample_rate to 1.0 to capture 100%
        # of transactions for tracing.
        traces_sample_rate=1.0,
    )

app = Flask(__name__)
if app.config["DEBUG"]:
    app.config.from_object("repo.config_dev")
else:
    app.config.from_object("repo.config")

# Setup logging with gunicorn
if __name__ != "__main__":
    gunicorn_logger = logging.getLogger("gunicorn.error")
    app.logger.handlers = gunicorn_logger.handlers
    app.logger.setLevel(gunicorn_logger.level)


db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

rpc_handler = HTTPAuthXMLRPCHandler("rpc")
rpc_handler.connect(app, "/rpc")
csrf.exempt(app.view_functions["rpc"])

from repo import auth, maintenance, models, plugins

from repo.helpers import create_superuser, su_exists, try_file_lock

# Check configured storage paths independently of the database on every startup.
os.makedirs(app.config["GBD_PLUGIN_PATH"], exist_ok=True)
os.makedirs(app.config["GBD_ICON_PATH"], exist_ok=True)

# Create missing tables on every startup. Changes to existing tables require
# schema migrations; create_all() cannot modify their columns or constraints.
# Lock this critical section so that at most one worker initializes the
# database.
if try_file_lock("/tmp/repo_init.lock"):
    db.create_all()
    if not su_exists():
        su = create_superuser()
        db.session.add(su)
        db.session.commit()
