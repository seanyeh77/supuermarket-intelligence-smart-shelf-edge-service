"""
Tests for production mode configuration
Verify that API documentation is disabled in production
"""

import os
import pytest


def test_settings_api_docs_enabled_default():
    """Test that API docs are enabled by default"""
    # Clear any existing environment variable
    os.environ.pop("API_DOCS_ENABLED", None)
    
    from app.config import Settings
    settings = Settings()
    
    assert settings.api_docs_enabled is True


def test_settings_api_docs_can_be_disabled():
    """Test that API docs can be disabled via environment variable"""
    os.environ["API_DOCS_ENABLED"] = "false"
    
    from app.config import Settings
    settings = Settings()
    
    assert settings.api_docs_enabled is False
    
    # Clean up
    os.environ.pop("API_DOCS_ENABLED", None)


def test_settings_api_docs_can_be_enabled():
    """Test that API docs can be explicitly enabled via environment variable"""
    os.environ["API_DOCS_ENABLED"] = "true"
    
    from app.config import Settings
    settings = Settings()
    
    assert settings.api_docs_enabled is True
    
    # Clean up
    os.environ.pop("API_DOCS_ENABLED", None)


@pytest.mark.asyncio
async def test_fastapi_docs_disabled_when_setting_false():
    """Test that FastAPI docs endpoints are None when api_docs_enabled is False"""
    os.environ["API_DOCS_ENABLED"] = "false"
    
    # Need to create a fresh FastAPI app with the disabled setting
    from fastapi import FastAPI
    from app.config import Settings
    
    settings = Settings()
    assert settings.api_docs_enabled is False
    
    # Create app like main.py does
    test_app = FastAPI(
        title="Test App",
        docs_url="/docs" if settings.api_docs_enabled else None,
        redoc_url="/redoc" if settings.api_docs_enabled else None,
        openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    )
    
    # Verify that docs URLs are None
    assert test_app.docs_url is None
    assert test_app.redoc_url is None
    assert test_app.openapi_url is None
    
    # Clean up
    os.environ.pop("API_DOCS_ENABLED", None)


@pytest.mark.asyncio
async def test_fastapi_docs_enabled_when_setting_true():
    """Test that FastAPI docs endpoints are available when api_docs_enabled is True"""
    os.environ["API_DOCS_ENABLED"] = "true"
    
    from fastapi import FastAPI
    from app.config import Settings
    
    settings = Settings()
    assert settings.api_docs_enabled is True
    
    # Create app like main.py does
    test_app = FastAPI(
        title="Test App",
        docs_url="/docs" if settings.api_docs_enabled else None,
        redoc_url="/redoc" if settings.api_docs_enabled else None,
        openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    )
    
    # Verify that docs URLs are set
    assert test_app.docs_url == "/docs"
    assert test_app.redoc_url == "/redoc"
    assert test_app.openapi_url == "/openapi.json"
    
    # Clean up
    os.environ.pop("API_DOCS_ENABLED", None)

