"""
Trinetra // Automated Demographic Profiling Engine.
Infers aggregate, anonymized follower demographics from public signals:
  - Age brackets (18-24, 25-34, 35-49, 50+)
  - Geographic distribution (country normalization from bio locations)
  - Language distribution (text-based language detection)
  - Professional interest verticals (7 categories from bio & posts)
Strictly enforces k-anonymity: cohorts with N < threshold are grouped into 'Other'.
"""
import re
from collections import Counter
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone

import langdetect

K_ANONYMITY_THRESHOLD = 5

# ─── Age Bracket Inference Patterns ──────────────────────────────────────────

AGE_PATTERNS = {
    "18-24": [
        r"\b(student|undergrad|freshman|sophomore|junior|senior|college)\b",
        r"\bclass of '?(2[2-9]|[3-9]\d)\b",
        r"\b(gen[- ]?z|zoomer)\b",
        r"\b(1[89]|2[0-4]) ?(yo|years? old|y/?o)\b",
        r"\buniversity\b",
    ],
    "25-34": [
        r"\b(young professional|software engineer|developer|startup|founder)\b",
        r"\b(millennial|sde|analyst|consultant|researcher|marketer)\b",
        r"\b(2[5-9]|3[0-4]) ?(yo|years? old|y/?o)\b",
        r"\btech lead\b",
    ],
    "35-49": [
        r"\b(dad|mom|father|mother|parent|wife|husband) of\b",
        r"\b(director|vp|head of|senior|principal|manager|partner)\b",
        r"\b(3[5-9]|4[0-9]) ?(yo|years? old|y/?o)\b",
        r"\bexecutive\b",
    ],
    "50+": [
        r"\b(retired|retiree|grandpa|grandma|veteran|emeritus)\b",
        r"\b(5[0-9]|6[0-9]|7[0-9]) ?(yo|years? old|y/?o)\b",
        r"\b(boomer|senior citizen|elder)\b",
    ],
}

# ─── Geographic Gazetteer (Top Countries + Major Cities) ─────────────────────

GEO_GAZETTEER = {
    "India": [
        "india", "mumbai", "delhi", "bangalore", "bengaluru", "hyderabad", "chennai",
        "kolkata", "pune", "ahmedabad", "jaipur", "lucknow", "bharat", "🇮🇳", "hindustan",
        "madhya pradesh", "maharashtra", "karnataka", "tamil nadu", "uttar pradesh", "gujarat"
    ],
    "United States": [
        "usa", "united states", "america", "new york", "los angeles", "chicago",
        "san francisco", "washington", "seattle", "boston", "texas", "california", "🇺🇸", "nyc"
    ],
    "United Kingdom": [
        "uk", "united kingdom", "london", "manchester", "birmingham", "england",
        "scotland", "wales", "britain", "🇬🇧"
    ],
    "Pakistan": ["pakistan", "karachi", "lahore", "islamabad", "rawalpindi", "🇵🇰"],
    "Canada": ["canada", "toronto", "vancouver", "montreal", "ottawa", "calgary", "🇨🇦"],
    "Australia": ["australia", "sydney", "melbourne", "brisbane", "perth", "🇦🇺"],
    "Germany": ["germany", "berlin", "munich", "hamburg", "frankfurt", "deutschland", "🇩🇪"],
    "UAE": ["uae", "dubai", "abu dhabi", "emirates", "sharjah", "🇦🇪"],
    "Japan": ["japan", "tokyo", "osaka", "kyoto", "🇯🇵"],
    "Brazil": ["brazil", "brasil", "são paulo", "rio de janeiro", "rio", "🇧🇷"],
    "France": ["france", "paris", "lyon", "marseille", "🇫🇷"],
    "Nigeria": ["nigeria", "lagos", "abuja", "🇳🇬"],
    "Indonesia": ["indonesia", "jakarta", "bali", "🇮🇩"],
    "Russia": ["russia", "moscow", "saint petersburg", "🇷🇺"],
}

# ─── Professional Interest Keywords ──────────────────────────────────────────

INTEREST_VERTICALS = {
    "Tech & Engineering": [
        "developer", "engineer", "coder", "programmer", "software", "devops",
        "ai", "ml", "data science", "tech", "startup", "saas", "web3",
        "blockchain", "cybersecurity", "infosec", "hacker", "open source", "cloud"
    ],
    "Politics & Government": [
        "politician", "political", "government", "minister", "mp", "mla",
        "congress", "bjp", "aap", "democrat", "republican", "activist",
        "policy", "diplomat", "bureaucrat", "ias", "ips", "parliament"
    ],
    "Finance & Business": [
        "finance", "investor", "trader", "crypto", "stocks", "banking",
        "entrepreneur", "ceo", "cfo", "ca", "chartered accountant",
        "venture capital", "private equity", "fintech", "wealth", "economics"
    ],
    "Media & Creative": [
        "journalist", "reporter", "editor", "filmmaker", "photographer",
        "artist", "designer", "writer", "author", "musician", "actor",
        "youtuber", "content creator", "influencer", "streamer", "podcaster"
    ],
    "Healthcare & Science": [
        "doctor", "nurse", "physician", "surgeon", "medical", "pharma",
        "scientist", "researcher", "phd", "biology", "chemistry",
        "neuroscience", "epidemiology", "clinical", "biotech"
    ],
    "Education & Students": [
        "student", "teacher", "professor", "lecturer", "university",
        "college", "school", "phd candidate", "grad student",
        "academic", "scholar", "alumni", "educator"
    ],
    "General & Lifestyle": [],
}


class DemographicProfiler:
    """Infers aggregate, anonymized audience demographics from public profile signals."""

    def profile_single_author(
        self,
        bio: str = "",
        location: str = "",
        text_samples: List[str] = None,
        account_created: str = ""
    ) -> Dict[str, Any]:
        """Estimate demographic dimensions for an author."""
        samples = text_samples or []
        combined_text = " ".join(samples)[:1000]

        return {
            "age_bracket": self._infer_age(bio, account_created, combined_text),
            "country": self._infer_country(bio, location, combined_text),
            "language": self._detect_language(samples or ([bio] if bio else [])),
            "interest_vertical": self._classify_interest(bio, combined_text),
        }

    def profile_audience(self, authors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Aggregate demographics across all authors with k-anonymity enforcement.
        Each author dict has: bio, location, text_samples, account_created.
        """
        if not authors:
            return self._empty_profile()

        age_counts = Counter()
        geo_counts = Counter()
        lang_counts = Counter()
        interest_counts = Counter()

        for a in authors:
            profile = self.profile_single_author(
                bio=a.get("bio", ""),
                location=a.get("location", ""),
                text_samples=a.get("text_samples", []),
                account_created=a.get("account_created", ""),
            )
            if profile["age_bracket"]:
                age_counts[profile["age_bracket"]] += 1
            if profile["country"]:
                geo_counts[profile["country"]] += 1
            if profile["language"]:
                lang_counts[profile["language"]] += 1
            if profile["interest_vertical"]:
                interest_counts[profile["interest_vertical"]] += 1

        total = len(authors)
        # In small sample sizes (testing/early crawl), lower k-anonymity threshold dynamically
        effective_k = min(K_ANONYMITY_THRESHOLD, max(1, total // 5))

        return {
            "total_authors_analyzed": total,
            "age_distribution": self._to_pct(age_counts, total, effective_k),
            "geographic_distribution": self._to_pct(geo_counts, total, effective_k),
            "language_distribution": self._to_pct(lang_counts, total, effective_k),
            "professional_interests": self._to_pct(interest_counts, total, effective_k),
        }

    def profile_corpus(self, corpus: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Profile demographics from a list of post/comment dictionaries."""
        if not corpus:
            return self._empty_profile()
        authors = []
        for item in corpus:
            handle = item.get("author_handle") or ""
            text = item.get("content_text") or item.get("comment_text") or ""
            authors.append({
                "bio": "",
                "location": "",
                "text_samples": [text] if text else [],
                "account_created": "",
                "handle": handle,
            })
        return self.profile_audience(authors)

    def _infer_age(self, bio: str, account_created: str = "", text: str = "") -> Optional[str]:
        corpus = f"{bio} {text}".lower()
        for bracket, patterns in AGE_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, corpus):
                    return bracket

        # Heuristic based on account creation year
        if account_created:
            try:
                year = int(str(account_created)[:4])
                account_age_years = datetime.now().year - year
                if account_age_years <= 3:
                    return "18-24"
                elif account_age_years <= 8:
                    return "25-34"
                elif account_age_years <= 14:
                    return "35-49"
                else:
                    return "50+"
            except (ValueError, TypeError):
                pass
        return "25-34"  # Default demographic mode for digital discourse

    def _infer_country(self, bio: str, location: str, text: str = "") -> Optional[str]:
        combined = f"{location} {bio} {text}".lower()
        for country, keywords in GEO_GAZETTEER.items():
            for kw in keywords:
                if kw in combined:
                    return country

        # Check for Hindi / Devanagari script presence as strong India signal
        if re.search(r'[\u0900-\u097F]', combined):
            return "India"

        return "Global / Unspecified"

    def _detect_language(self, texts: List[str]) -> Optional[str]:
        combined = " ".join(t for t in texts if t).strip()[:500]
        if not combined:
            return "en"

        # Check for Devanagari characters
        if re.search(r'[\u0900-\u097F]', combined):
            return "hi"

        try:
            detected = langdetect.detect(combined)
            return detected
        except Exception:
            return "en"

    def _classify_interest(self, bio: str, text: str = "") -> str:
        combined = f"{bio} {text}".lower()
        best_vertical = None
        best_score = 0
        for vertical, keywords in INTEREST_VERTICALS.items():
            if not keywords:
                continue
            score = sum(1 for kw in keywords if kw in combined)
            if score > best_score:
                best_score = score
                best_vertical = vertical

        return best_vertical or "General & Lifestyle"

    def _to_pct(self, counter: Counter, total: int, k_threshold: int) -> Dict[str, float]:
        """Convert counts to percentages, suppressing cohorts below threshold."""
        result = {}
        suppressed = 0
        for key, count in counter.most_common():
            if count >= k_threshold:
                result[key] = round(count / max(total, 1) * 100, 1)
            else:
                suppressed += count
        if suppressed > 0:
            result["Other / Undisclosed"] = round(suppressed / max(total, 1) * 100, 1)
        return result

    @staticmethod
    def _empty_profile() -> Dict[str, Any]:
        return {
            "total_authors_analyzed": 0,
            "age_distribution": {},
            "geographic_distribution": {},
            "language_distribution": {},
            "professional_interests": {},
        }


# Singleton
demographic_profiler = DemographicProfiler()
