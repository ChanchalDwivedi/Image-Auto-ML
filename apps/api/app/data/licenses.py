"""Conservative provider metadata and licensing rules."""

from dataclasses import dataclass
from datetime import date
import re
from typing import Any


ALLOWED_LICENSE_TOKENS = frozenset({"cc0", "public domain", "public-domain", "cc by", "cc-by"})
REVIEW_LICENSE_TOKENS = frozenset({"cc by-sa", "cc-by-sa", "cc by-nc", "cc by-nd", "unknown", "all rights reserved"})


@dataclass(frozen=True)
class AssetManifest:
    provider: str
    source_url: str
    image_url: str
    creator: str | None
    license_name: str
    license_url: str
    retrieved_on: date
    class_label: str
    checksum_sha256: str | None = None
    attribution: str | None = None
    license_version: str | None = None
    metadata_snapshot: dict[str, Any] | None = None


def normalize_license(value: Any) -> str:
    return " ".join(str(value or "").strip().casefold().replace("_", " ").split())


def license_decision(value: Any) -> str:
    """Return allow/review/reject; public visibility never implies permission."""
    token = normalize_license(value)
    if token in ALLOWED_LICENSE_TOKENS or re.fullmatch(r"cc by(?: \d+(?:\.\d+)*)?", token):
        return "allow"
    if token in REVIEW_LICENSE_TOKENS or not token:
        return "review"
    return "reject"


def collection_license_decision(value: Any, *, allow_cc_by: bool = False) -> str:
    """Apply the stricter automated-collection gate used by provider adapters."""
    decision = license_decision(value)
    if decision == "allow" and normalize_license(value).startswith(("cc by", "cc-by")) and not allow_cc_by:
        return "review"
    return decision


def manifest_from_metadata(metadata: dict[str, Any], *, class_label: str, retrieved_on: date) -> AssetManifest | None:
    provider = str(metadata.get("provider", "")).strip()
    source_url = str(metadata.get("source_url", "")).strip()
    image_url = str(metadata.get("image_url", "")).strip()
    license_name = normalize_license(metadata.get("license"))
    license_url = str(metadata.get("license_url", "")).strip()
    if not provider or not source_url or not image_url or collection_license_decision(license_name) != "allow" or not license_url:
        return None
    return AssetManifest(
        provider, source_url, image_url, (str(metadata.get("creator")).strip() or None),
        license_name, license_url, retrieved_on, class_label.strip(), None,
        (str(metadata.get("attribution")).strip() or None),
        (str(metadata.get("license_version")).strip() or None),
        dict(metadata),
    )
