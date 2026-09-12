"""
Temporal Normalization Engine.
Resolves relative timestamps ("yesterday", "last Friday", "3 hours ago")
and unstructured date formats into explicit ISO 8601 UTC timestamps,
anchored to the article's publish/ingestion timestamp.
"""

from __future__ import annotations
import re
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
import dateutil.parser

from news_aggregator_agent.models.article import TemporalMetadata


class TemporalNormalizer:
    """
    Normalizes diverse time formats and relative phrases into explicit UTC ISO 8601 timestamps.
    """

    RELATIVE_PATTERNS = [
        # "X minutes/hours/days/weeks/months/years ago"
        (r"(\d+)\s*(?:mins?|minutes?)\s*ago", "minutes"),
        (r"(\d+)\s*(?:hrs?|hours?)\s*ago", "hours"),
        (r"(\d+)\s*days?\s*ago", "days"),
        (r"(\d+)\s*weeks?\s*ago", "weeks"),
        (r"(\d+)\s*months?\s*ago", "months"),
        (r"(\d+)\s*years?\s*ago", "years"),
        # "an hour ago", "a day ago", "a minute ago"
        (r"\ban?\s+(?:min|minute)\s+ago", ("fixed", timedelta(minutes=1))),
        (r"\ban?\s+hour\s+ago", ("fixed", timedelta(hours=1))),
        (r"\ba\s+day\s+ago", ("fixed", timedelta(days=1))),
        (r"\ba\s+week\s+ago", ("fixed", timedelta(weeks=1))),
        (r"\ba\s+month\s+ago", ("fixed", timedelta(days=30))),
        # "just now", "moments ago", "recently"
        (r"\b(?:just now|moments ago|seconds ago|right now)\b", ("fixed", timedelta(seconds=0))),
        # "yesterday"
        (r"\byesterday(?:\s+at\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?)?\b", "yesterday"),
        # "today"
        (r"\btoday(?:\s+at\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?)?\b", "today"),
        # "last monday/tuesday/etc."
        (r"\blast\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", "weekday"),
    ]

    WEEKDAYS = {
        "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
        "friday": 4, "saturday": 5, "sunday": 6
    }

    @classmethod
    def normalize(
        cls,
        raw_timestamp: Optional[str],
        anchor_date: Optional[datetime] = None
    ) -> TemporalMetadata:
        """
        Convert a raw date string or relative text to explicit ISO 8601 UTC.
        
        Args:
            raw_timestamp: Raw string like '2 hours ago', 'yesterday', '2026-08-18T12:00:00Z'
            anchor_date: Datetime to anchor relative calculations against (defaults to now UTC)
        """
        if anchor_date is None:
            anchor_date = datetime.now(timezone.utc)
        elif anchor_date.tzinfo is None:
            anchor_date = anchor_date.replace(tzinfo=timezone.utc)
        else:
            anchor_date = anchor_date.astimezone(timezone.utc)

        if not raw_timestamp or not raw_timestamp.strip():
            return TemporalMetadata(
                published_at=anchor_date,
                normalized_date_str=anchor_date.strftime("%Y-%m-%dT%H:%M:%SZ"),
                is_relative=False,
                original_str=None
            )

        clean_raw = raw_timestamp.strip()
        lower_raw = clean_raw.lower()

        # Check relative patterns
        dt, is_rel = cls._parse_relative(lower_raw, anchor_date)
        if dt:
            return TemporalMetadata(
                published_at=dt,
                normalized_date_str=dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                is_relative=is_rel,
                original_str=raw_timestamp
            )

        # Try standard dateutil parser for ISO/RFC dates
        try:
            parsed = dateutil.parser.parse(clean_raw, fuzzy=True, default=anchor_date)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            else:
                parsed = parsed.astimezone(timezone.utc)

            return TemporalMetadata(
                published_at=parsed,
                normalized_date_str=parsed.strftime("%Y-%m-%dT%H:%M:%SZ"),
                is_relative=False,
                original_str=raw_timestamp
            )
        except Exception:
            pass

        # Fallback to anchor_date
        return TemporalMetadata(
            published_at=anchor_date,
            normalized_date_str=anchor_date.strftime("%Y-%m-%dT%H:%M:%SZ"),
            is_relative=False,
            original_str=raw_timestamp
        )

    @classmethod
    def _parse_relative(cls, text: str, anchor: datetime) -> Tuple[Optional[datetime], bool]:
        """Parse relative time expressions."""
        # 1. Fixed timedelta matches
        for pattern, action in cls.RELATIVE_PATTERNS:
            match = re.search(pattern, text)
            if not match:
                continue

            if isinstance(action, tuple) and action[0] == "fixed":
                return anchor - action[1], True

            if action == "minutes":
                val = int(match.group(1))
                return anchor - timedelta(minutes=val), True

            if action == "hours":
                val = int(match.group(1))
                return anchor - timedelta(hours=val), True

            if action == "days":
                val = int(match.group(1))
                return anchor - timedelta(days=val), True

            if action == "weeks":
                val = int(match.group(1))
                return anchor - timedelta(weeks=val), True

            if action == "months":
                val = int(match.group(1))
                return anchor - timedelta(days=val * 30), True

            if action == "years":
                val = int(match.group(1))
                return anchor - timedelta(days=val * 365), True

            if action == "yesterday":
                target = anchor - timedelta(days=1)
                return cls._apply_time_components(target, match), True

            if action == "today":
                return cls._apply_time_components(anchor, match), True

            if action == "weekday":
                target_day_name = match.group(1)
                target_day_num = cls.WEEKDAYS[target_day_name]
                current_day_num = anchor.weekday()
                days_ago = (current_day_num - target_day_num) % 7
                if days_ago == 0:
                    days_ago = 7  # "last X" refers to previous week's occurrence
                return anchor - timedelta(days=days_ago), True

        return None, False

    @staticmethod
    def _apply_time_components(base_dt: datetime, match: re.Match) -> datetime:
        """Apply hour/min/am-pm from regex match if present."""
        if len(match.groups()) >= 2 and match.group(1) and match.group(2):
            hr = int(match.group(1))
            mn = int(match.group(2))
            sec = int(match.group(3)) if len(match.groups()) >= 3 and match.group(3) else 0
            meridiem = match.group(4).lower() if len(match.groups()) >= 4 and match.group(4) else None
            
            if meridiem == "pm" and hr < 12:
                hr += 12
            elif meridiem == "am" and hr == 12:
                hr = 0
            
            return base_dt.replace(hour=hr, minute=mn, second=sec, microsecond=0)
        return base_dt
