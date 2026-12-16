from flask import Flask
from config import Config
from blueprints.oltp_routes import oltp_bp
from blueprints.catalog_routes import catalog_bp
from blueprints.propagare_routes import propagare_bp
from blueprints.rapoarte_routes import rapoarte_bp
from db.oracle_conn import close_oltp_conn


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.register_blueprint(oltp_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(propagare_bp)
    app.register_blueprint(rapoarte_bp)
    app.teardown_appcontext(close_oltp_conn)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
