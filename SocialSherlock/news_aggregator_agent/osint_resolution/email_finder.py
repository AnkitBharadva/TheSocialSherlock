"""
OSINT Contact Point & Email Discovery Engine.
Scrapes and validates personal vs. corporate/official email addresses and press offices.
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Optional, Set, Tuple
from urllib.parse import urlparse

from news_aggregator_agent.models.handle import ContactPoint, HandleScope

logger = logging.getLogger(__name__)


class EmailFinder:
    """
    Discovers, validates, and classifies email addresses into Personal vs. Corporate/Official.
    """

    EMAIL_REGEX = re.compile(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    )

    PUBLIC_EMAIL_DOMAINS: Set[str] = {
        "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com",
        "proton.me", "aol.com", "icloud.com", "zoho.com", "yandex.com", "gmx.com"
    }

    OFFICIAL_TLDS: Set[str] = {
        ".gov", ".gov.in", ".nic.in", ".mil", ".edu", ".ac.in", ".gov.uk", ".gov.au"
    }

    GARBAGE_EXTENSIONS: Set[str] = {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".js", ".css", ".woff"
    }

    @classmethod
    def extract_emails_from_text(
        cls,
        text: str,
        entity_id: str,
        source_url: Optional[str] = None,
        entity_org: Optional[str] = None
    ) -> List[ContactPoint]:
        """
        Extract email addresses from text / article bodies, validate format,
        and categorize scope as PERSONAL vs. CORPORATE/OFFICIAL.
        """
        if not text:
            return []

        raw_matches = cls.EMAIL_REGEX.findall(text)
        contact_points: List[ContactPoint] = []
        seen_emails: Set[str] = set()

        for match in raw_matches:
            email_clean = match.lower().strip()

            domain = email_clean.split("@")[-1]

            # Ignore false positives like filename.png@2x
            if any(email_clean.endswith(ext) for ext in cls.GARBAGE_EXTENSIONS):
                continue
            if any(email_clean.startswith(pfx) for pfx in ["example@", "sample@", "test@test."]) or domain in {"example.com", "example.org", "test.com", "sample.com", "domain.com"}:
                continue

            if email_clean in seen_emails:
                continue
            seen_emails.add(email_clean)

            scope, is_verified_domain, role_desc = cls._classify_email_scope(email_clean, domain, entity_org)

            c_id = ContactPoint.generate_id(entity_id, email_clean)
            contact_points.append(
                ContactPoint(
                    contact_id=c_id,
                    entity_id=entity_id,
                    contact_type="email",
                    value=email_clean,
                    scope=scope,
                    is_verified_domain=is_verified_domain,
                    source_url=source_url,
                    role_description=role_desc
                )
            )

        return contact_points

    @classmethod
    def _classify_email_scope(
        cls,
        email: str,
        domain: str,
        entity_org: Optional[str] = None
    ) -> Tuple[HandleScope, bool, str]:
        """Classify email into Personal vs Corporate / Official."""
        # 1. Official Government or Institutional TLD
        if any(domain.endswith(tld) for tld in cls.OFFICIAL_TLDS):
            return HandleScope.OFFICIAL, True, "Official Government / Institutional Contact"

        # 2. Public webmail providers -> Personal
        if domain in cls.PUBLIC_EMAIL_DOMAINS:
            return HandleScope.PERSONAL, False, "Personal Webmail Contact"

        # 3. Dedicated domain matching entity org or press office
        if any(kw in email for kw in ["press@", "media@", "contact@", "office@", "spokesperson@", "info@", "desk@"]):
            return HandleScope.CORPORATE, True, "Official Press / Bureau Office"

        if entity_org:
            org_clean = entity_org.lower().strip()
            domain_parts = domain.lower().split(".")
            if len(org_clean) >= 4 and any(org_clean in part for part in domain_parts[:-1]):
                return HandleScope.CORPORATE, True, f"Official {entity_org} Domain Contact"
            elif len(org_clean) < 4 and any(org_clean == part for part in domain_parts[:-1]):
                return HandleScope.CORPORATE, True, f"Official {entity_org} Domain Contact"

        return HandleScope.CORPORATE, False, "Corporate / Organizational Contact"
