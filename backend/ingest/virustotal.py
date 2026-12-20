"""Asks VirusTotal what the antivirus programs say about a file.

Only the SHA-256 is sent, never the file. Its public API allows 4 requests a
minute and 500 a day, and has conditions on who may use it (docs/development.md).
"""

from __future__ import annotations

import json
import time
from http import HTTPStatus
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings

from ingest.records import SourceError

FILES = "https://www.virustotal.com/api/v3/files/"
SECONDS_BETWEEN = 15.0
TIMEOUT_SECONDS = 30


class VirusTotalError(SourceError):
    """VirusTotal did not answer, or the quota of today is spent."""


class VirusTotal:
    """A client that keeps to the limit of requests per minute."""

    def __init__(self, key: str) -> None:
        """Start.

        Args:
            key: The key of the API.
        """
        self._key = key
        self._next = 0.0

    def detections(self, checksum: str) -> int:
        """Count the antivirus programs that flag a file.

        Args:
            checksum: Its SHA-256.

        Returns:
            How many; 0 also when VirusTotal has never seen the file, which
            says nothing about it.

        Raises:
            VirusTotalError: It did not say.
        """
        time.sleep(max(0.0, self._next - time.monotonic()))
        self._next = time.monotonic() + SECONDS_BETWEEN
        request = Request(FILES + checksum, headers={"x-apikey": self._key, "User-Agent": settings.USER_AGENT})  # noqa: S310 - always https
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as answer:  # noqa: S310 - always https
                stats = json.load(answer)["data"]["attributes"]["last_analysis_stats"]
                return int(stats["malicious"]) + int(stats["suspicious"])
        except HTTPError as error:
            if error.code == HTTPStatus.NOT_FOUND:
                return 0
            msg = f"VirusTotal answered {error.code}."
            raise VirusTotalError(msg) from error
        except (OSError, ValueError, KeyError, TypeError) as error:
            msg = f"VirusTotal did not answer: {type(error).__name__}."
            raise VirusTotalError(msg) from error
