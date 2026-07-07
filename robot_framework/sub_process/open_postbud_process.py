"""This module handles interactions with OpenPostbud API."""

import base64
from datetime import datetime, timedelta
from functools import lru_cache

import requests
from OpenOrchestrator.orchestrator_connection.connection import OrchestratorConnection

from robot_framework import config


# pylint: disable-next=too-few-public-methods
class OpenPostbudAccess:
    """An object for handling access to the OpenPostbud API."""
    def __init__(self, orchestrator_connection: OrchestratorConnection):
        self.domain = orchestrator_connection.get_constant(config.OPENPOSTBUD_DOMAIN).value
        self._api_key = orchestrator_connection.get_credential(config.OPENPOSTBUD_KEY).password
        self._token = None
        self._token_expiry = None

    def get_bearer_token(self) -> str:
        """Get a valid bearer token. Reuse the previous one if it's still valid."""
        if self._token is None or self._token_expiry is None or self._token_expiry < datetime.now():
            response = requests.post(f"{self.domain}/auth/token", headers={"API-key": self._api_key}, timeout=10)
            response.raise_for_status()
            result = response.json()

            self._token = result["access_token"]
            self._token_expiry = datetime.now() + timedelta(seconds=result["expires_in"]-300)

        return self._token


def get_letter_ids(shipment_id: str, openpostbud_access: OpenPostbudAccess) -> tuple[str, list[str]]:
    """Get all the letter ids in the given OpenPostbud shipment.

    Args:
        shipment_id: The id of the shipment.
        headers: The security header for OpenPostbud.
        domain: The domain of OpenPostbud.

    Returns:
        The name of the shipment and a list of letter ids.
    """
    headers = {"Authorization": "Bearer " + openpostbud_access.get_bearer_token()}
    response = requests.get(f"{openpostbud_access.domain}/api/shipment/{shipment_id}", headers=headers, timeout=10)
    response.raise_for_status()
    response_json = response.json()

    return response_json["name"], response_json['letter_ids']


def download_letter(letter_id: str, openpostbud_access: OpenPostbudAccess) -> tuple[str, str, bytes]:
    """Get the merged pdf file for the given letter in OpenPostbud.

    Args:
        letter_id: The id of the letter.
        headers: The security header for OpenPostbud.
        domain: The domain of OpenPostbud.

    Returns:
        The status and recipient of the letter and the merged pdf file as bytes.
    """
    headers = {"Authorization": "Bearer " + openpostbud_access.get_bearer_token()}
    response = requests.get(f"{openpostbud_access.domain}/api/letter/{letter_id}", headers=headers, timeout=30)
    response.raise_for_status()

    letter_json = response.json()

    return letter_json["status"], letter_json["recipient_id"], base64.b64decode(letter_json['letter_pdf'])


@lru_cache
def get_attachment_files(shipment_id: str, openpostbud_access: OpenPostbudAccess) -> list[tuple[str, bytes]]:
    """Get attachment files for the given shipment.
    The function is cached to avoid fetching the same files multiple times.

    Args:
        shipment_id: The shipment's id.
        openpostbud_access: The OpenPostbudAccess object used to authenticate.

    Returns:
        A list of tuples with file names and file bytes.
    """
    headers = {"Authorization": "Bearer " + openpostbud_access.get_bearer_token()}
    response = requests.get(f"{openpostbud_access.domain}/api/shipment/{shipment_id}/attachments", headers=headers, timeout=10)
    response.raise_for_status()
    response_json = response.json()

    return [(a["file_name"], base64.b64decode(a["file_data"])) for a in response_json]
