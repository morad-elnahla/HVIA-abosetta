"""Keep test imports in local mode even when the checkout has a showcase .env."""

import os

os.environ.update(APP_ENV="development", APP_MODE="private", DATABASE_URL="sqlite://")
