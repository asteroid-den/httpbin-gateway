"""The container's HEALTHCHECK: exits 0 when the app answers /health."""

import sys
import urllib.request

from gateway.config import get_settings


def main() -> int:
    url = f"http://127.0.0.1:{get_settings().port}/health"

    try:
        with urllib.request.urlopen(url, timeout=4) as response:
            return 0 if response.status == 200 else 1  # noqa: PLR2004

    except OSError:
        return 1


if __name__ == "__main__":
    sys.exit(main())
