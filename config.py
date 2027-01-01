"""Server-specific settings, read from the environment.

Discord role, channel and server IDs differ for every server, so none of them
live in the code. Copy .env.example to .env and fill them in.
"""
import os

from dotenv import load_dotenv

load_dotenv()


def _id(name: str) -> int:
    """A Discord ID from the environment, or 0 when it is not set."""
    return int(os.getenv(name) or 0)


# Whitehacks 2026 server
WHITEHACKS_GUILD_ID = _id("WHITEHACKS_GUILD_ID")
WHITEHACKS_WELCOME_CHANNEL_ID = _id("WHITEHACKS_WELCOME_CHANNEL_ID")
WHITEHACKS_VERIFY_CHANNEL_ID = _id("WHITEHACKS_VERIFY_CHANNEL_ID")
PARTICIPANT_ROLE_ID = _id("PARTICIPANT_ROLE_ID")
EXCO_ROLE_ID = _id("EXCO_ROLE_ID")
DIRECTOR_ROLE_ID = _id("DIRECTOR_ROLE_ID")
OWNER_ID = _id("OWNER_ID")

# Support ticket categories
SUPPORT_CATEGORY_ID = _id("SUPPORT_CATEGORY_ID")
ARCHIVE_CATEGORY_ID = _id("ARCHIVE_CATEGORY_ID")
GENERAL_SUPPORT_CATEGORY_ID = _id("GENERAL_SUPPORT_CATEGORY_ID")

# Club server (the 2025 flow)
LEGACY_VERIFIED_ROLE_ID = _id("LEGACY_VERIFIED_ROLE_ID")
LEGACY_VERIFY_CHANNEL_ID = _id("LEGACY_VERIFY_CHANNEL_ID")
LEGACY_WELCOME_CHANNEL_ID = _id("LEGACY_WELCOME_CHANNEL_ID")

# Address the verification emails are sent from
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "no-reply@example.com")
