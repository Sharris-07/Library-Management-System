"""Flask application factory and same-origin production frontend serving."""
from pathlib import Path

from flask import Flask, abort, current_app, send_from_directory
from flask_cors import CORS

from .config import Config
from .extensions import mongo
from .routes import register_routes
from .utils.audit import capture_actor_before_request, record_successful_mutation


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend-react" / "dist"


def create_app(test_config=None):
    # The React production build is served by Flask in deployment. During local
    # development Vite serves the frontend independently and proxies /api.
    app = Flask(__name__, static_folder=None)

    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is not configured in .env.")

    mongo.init_app(app)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ALLOWED_ORIGINS"]
            }
        },
        supports_credentials=True,
    )

    app.before_request(capture_actor_before_request)
    app.after_request(record_successful_mutation)

    register_routes(app)

    # Serve the built single-page application when frontend assets exist.
    # This keeps the browser and session cookie on the same origin in production.
    if FRONTEND_DIST.is_dir() and (FRONTEND_DIST / "index.html").is_file():
        @app.get("/")
        def frontend_index():
            return send_from_directory(FRONTEND_DIST, "index.html")

        @app.get("/<path:requested_path>")
        def frontend_routes(requested_path):
            if requested_path == "api" or requested_path.startswith("api/"):
                abort(404)

            candidate = (FRONTEND_DIST / requested_path).resolve()
            try:
                candidate.relative_to(FRONTEND_DIST.resolve())
            except ValueError:
                abort(404)

            if candidate.is_file():
                return send_from_directory(FRONTEND_DIST, requested_path)

            # React Router handles client-side routes such as /student/dashboard.
            return send_from_directory(FRONTEND_DIST, "index.html")

    return app
