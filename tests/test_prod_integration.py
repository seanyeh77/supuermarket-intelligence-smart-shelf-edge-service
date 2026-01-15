"""
Integration test for prod mode
"""

import pytest


@pytest.mark.skipif(True, reason="Manual test - requires starting actual server")
def test_prod_mode_disables_docs():
    """
    Manual integration test to verify prod mode disables docs

    To run manually:
    1. Start server: uv run prod &
    2. Wait for startup
    3. Test endpoints
    4. Stop server
    """
    # This is a placeholder for manual testing
    # Actual automated integration test would be complex
    pass


def test_prod_function_creates_app_without_docs():
    """Test that prod() function configuration disables docs"""
    import os

    # Simulate prod environment
    os.environ["API_DOCS_ENABLED"] = "false"

    # Clear settings cache
    from app import config

    config._settings = None

    # Create app like prod() does
    from app.main import create_app

    app = create_app()

    # Verify docs are disabled
    assert app.docs_url is None, "Docs should be disabled in prod mode"
    assert app.redoc_url is None, "ReDoc should be disabled in prod mode"
    assert app.openapi_url is None, "OpenAPI should be disabled in prod mode"

    # Cleanup
    del os.environ["API_DOCS_ENABLED"]
    config._settings = None
