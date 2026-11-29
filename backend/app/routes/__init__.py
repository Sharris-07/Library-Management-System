from .auth import auth_bp
from .catalogue import catalogue_bp
from .entry_booking import entry_booking_bp
from .health import health_bp
from .loans import loans_bp
from .book_reservations import book_reservations_bp
from .fines import fines_bp
from .audit_logs import audit_bp
from .users import users_bp
from .system_settings import settings_bp


def register_routes(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(catalogue_bp, url_prefix="/api")
    app.register_blueprint(entry_booking_bp, url_prefix="/api")
    app.register_blueprint(loans_bp, url_prefix="/api")
    app.register_blueprint(book_reservations_bp, url_prefix="/api")
    app.register_blueprint(fines_bp, url_prefix="/api")
    app.register_blueprint(audit_bp, url_prefix="/api")
    app.register_blueprint(users_bp, url_prefix="/api")
    app.register_blueprint(settings_bp, url_prefix="/api")
