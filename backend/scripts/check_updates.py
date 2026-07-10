"""
Check for updates to Presidio and other key dependencies.
Queries PyPI JSON API and compares with installed versions.
"""

import json
import urllib.request
from importlib.metadata import version as installed_version, PackageNotFoundError

PACKAGES_TO_CHECK = [
    "presidio-analyzer",
    "presidio-anonymizer",
    "presidio-image-redactor",
    "spacy",
    "Flask",
]


def check_pypi_version(package: str) -> str | None:
    """Query PyPI JSON API for latest version of a package."""
    url = f"https://pypi.org/pypi/{package}/json"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            return data["info"]["version"]
    except Exception:
        return None


def get_update_report() -> list[dict]:
    """Compare installed vs latest versions for key packages."""
    report = []
    for pkg in PACKAGES_TO_CHECK:
        try:
            current = installed_version(pkg)
        except PackageNotFoundError:
            current = None

        latest = check_pypi_version(pkg)

        update_available = False
        if current and latest and current != latest:
            update_available = True

        report.append({
            "package": pkg,
            "current": current,
            "latest": latest,
            "update_available": update_available,
            "pypi_url": f"https://pypi.org/project/{pkg}/",
            "changelog_url": _get_changelog_url(pkg),
        })
    return report


def _get_changelog_url(package: str) -> str:
    """Return changelog URL for known packages."""
    urls = {
        "presidio-analyzer": "https://github.com/microsoft/presidio/releases",
        "presidio-anonymizer": "https://github.com/microsoft/presidio/releases",
        "presidio-image-redactor": "https://github.com/microsoft/presidio/releases",
        "spacy": "https://github.com/explosion/spaCy/releases",
        "Flask": "https://github.com/pallets/flask/releases",
    }
    return urls.get(package, "")


if __name__ == "__main__":
    print("Checking for updates...\n")
    for item in get_update_report():
        status = "UPDATE AVAILABLE" if item["update_available"] else "up to date"
        current = item["current"] or "not installed"
        latest = item["latest"] or "unknown"
        print(f"  {item['package']:30s} {current:>12s} -> {latest:>12s}  [{status}]")
