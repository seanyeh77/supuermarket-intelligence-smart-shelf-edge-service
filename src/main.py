"""
Top-level entry point for Smart Shelf Edge Service.

This module serves as the main entry point for the application, re-exporting
the core application factory and entry point functions from app.main, and
providing a standalone `main()` function for direct invocation and CI validation.

Usage:
    # Run in development mode
    uv run dev

    # Run in production mode
    uv run prod

    # CI validation
    python -c "from src.main import main; print('Import successful')"

    # Direct execution
    python -m src.main
"""

import os


def main() -> None:
    """
    Main entry point for the Smart Shelf Edge Service.

    Selects the run mode based on the RUN_MODE environment variable:
      - RUN_MODE=prod  -> production mode (API docs disabled)
      - RUN_MODE=dev   -> development mode (default, API docs enabled)

    This function is also used by GitLab CI to validate the build.
    """
    from app.main import dev, prod

    run_mode = os.getenv("RUN_MODE", "dev").lower()

    if run_mode == "prod":
        prod()
    else:
        dev()


def create_app():
    """
    Application factory. Creates and returns a configured FastAPI instance.

    Delegates to app.main.create_app. Environment variables (e.g. ENV_FILE,
    SENSOR_MODE, API_DOCS_ENABLED) should be set before calling this function.

    Returns:
        FastAPI: Configured application instance.
    """
    from app.main import create_app as _create_app

    return _create_app()


def dev() -> None:
    """
    Start the service in development mode.

    - Loads environment from .env.dev
    - Enables Swagger UI and ReDoc at /docs and /redoc
    - Suitable for local development and debugging
    """
    from app.main import dev as _dev

    _dev()


def prod() -> None:
    """
    Start the service in production mode.

    - Loads environment from .env
    - Disables API documentation endpoints for security
    - Suitable for deployment on edge devices
    """
    from app.main import prod as _prod

    _prod()


# Module-level app instance (None if ENV_FILE is not set)
# Mirrors the lazy initialisation pattern used in app.main
def _get_app():
    if os.getenv("ENV_FILE"):
        from app.main import app as _app

        return _app
    return None


app = _get_app()

__all__ = ["main", "create_app", "dev", "prod", "app"]


if __name__ == "__main__":
    main()
