"""
Identity Verification Module — Cross-check extracted data against declared and CNAS data.

Stage 9 of the pipeline: compares the fields extracted by OCR/NER from the document
with the data entered by the user in the form and the data stored in the CNAS database.

This is a rule-based verification that detects:
- Mismatches between document and form (typos, fraud attempts)
- Mismatches between document and CNAS (outdated info, identity theft)
- Missing fields (incomplete extraction or missing data)
- Format inconsistencies (date formats, name transliterations)

No ML needed — this is deterministic comparison logic.
"""

from difflib import SequenceMatcher
from loguru import logger

from app.config import settings
from app.core.runtime_config import runtime_config


class IdentityVerifier:
    """
    Cross-checks extracted document data against form input and CNAS records.

    Usage:
        verifier = IdentityVerifier()
        result = verifier.verify(
            extracted=extracted_data,
            form_data=form_data,
            cnas_data=cnas_data,  # Optional
        )
    """

    def verify(
        self,
        extracted: dict,
        form_data: dict,
        cnas_data: dict | None = None,
    ) -> "VerificationResult":
        """
        Run identity verification.

        Args:
            extracted: Fields extracted from the document by OCR/NER.
                       Keys: nom, prenom, date_naissance, numero_identite, etc.
            form_data: Fields entered by the user in the submission form.
                       Same keys as extracted.
            cnas_data: Fields from the CNAS database (optional).
                       Same keys as extracted.

        Returns:
            VerificationResult with per-field comparisons and overall score.
        """
        comparisons = []

        # Document vs Form
        doc_vs_form = self._compare_sources(
            extracted, form_data, "document", "formulaire"
        )
        comparisons.extend(doc_vs_form)

        # Document vs CNAS (if available)
        doc_vs_cnas = []
        if cnas_data:
            doc_vs_cnas = self._compare_sources(
                extracted, cnas_data, "document", "CNAS"
            )
            comparisons.extend(doc_vs_cnas)

        # Form vs CNAS (if available)
        form_vs_cnas = []
        if cnas_data:
            form_vs_cnas = self._compare_sources(
                form_data, cnas_data, "formulaire", "CNAS"
            )
            comparisons.extend(form_vs_cnas)

        # Compute overall verification score
        overall_score = self._compute_overall_score(comparisons)
        anomalies = [c for c in comparisons if c["status"] != "match"]

        logger.debug(
            f"Verification: score={overall_score:.2f}, "
            f"{len(anomalies)} anomalies out of {len(comparisons)} checks"
        )

        return VerificationResult(
            score=overall_score,
            comparisons=comparisons,
            anomalies=anomalies,
            doc_vs_form_score=self._compute_source_score(doc_vs_form),
            doc_vs_cnas_score=self._compute_source_score(doc_vs_cnas) if doc_vs_cnas else None,
            form_vs_cnas_score=self._compute_source_score(form_vs_cnas) if form_vs_cnas else None,
        )

    def _compare_sources(
        self,
        source_a: dict,
        source_b: dict,
        name_a: str,
        name_b: str,
    ) -> list[dict]:
        """Compare two data sources field by field."""
        comparisons = []

        all_fields = set(list(source_a.keys()) + list(source_b.keys()))

        for field in all_fields:
            weight = runtime_config.field_weights.get(field, 0.05)

            val_a = self._normalize(source_a.get(field))
            val_b = self._normalize(source_b.get(field))

            comparison = {
                "field": field,
                "source_a": name_a,
                "source_b": name_b,
                "value_a": val_a,
                "value_b": val_b,
                "weight": weight,
            }

            if val_a is None and val_b is None:
                comparison["status"] = "both_missing"
                comparison["score"] = 1.0
                comparison["severity"] = "low"
            elif val_a is None or val_b is None:
                comparison["status"] = "one_missing"
                comparison["score"] = 0.5
                comparison["severity"] = "medium"
                comparison["message"] = (
                    f"Champ '{field}' présent dans {name_a if val_a else name_b} "
                    f"mais absent dans {name_b if val_a else name_a}"
                )
            else:
                score, status = self._compare_field(field, val_a, val_b)
                comparison["score"] = score
                comparison["status"] = status

                if status == "match":
                    comparison["severity"] = "none"
                elif status == "close_match":
                    comparison["severity"] = "low"
                    comparison["message"] = (
                        f"Légère différence pour '{field}': "
                        f"'{val_a}' ({name_a}) vs '{val_b}' ({name_b})"
                    )
                else:
                    comparison["severity"] = "high" if weight >= 0.15 else "medium"
                    comparison["message"] = (
                        f"Incohérence pour '{field}': "
                        f"'{val_a}' ({name_a}) ≠ '{val_b}' ({name_b})"
                    )

            comparisons.append(comparison)

        return comparisons

    def _compare_field(self, field: str, val_a: str, val_b: str) -> tuple[float, str]:
        """
        Compare two field values with field-specific logic.
        Returns (score, status) where score is 0-1.
        """
        if val_a == val_b:
            return 1.0, "match"

        # Date comparison: normalize separators before comparing
        if "date" in field:
            return self._compare_dates(val_a, val_b)

        # Name comparison: case-insensitive, accent-tolerant
        if field in ("nom", "prenom", "lieu_naissance", "nationalite"):
            return self._compare_names(val_a, val_b)

        # Sex: simple M/F comparison
        if field == "sexe":
            a = val_a.upper().strip()
            b = val_b.upper().strip()
            if a == b:
                return 1.0, "match"
            return 0.0, "mismatch"

        # Numero: strip spaces, case-insensitive
        if "numero" in field:
            a = val_a.replace(" ", "").replace("-", "").upper()
            b = val_b.replace(" ", "").replace("-", "").upper()
            if a == b:
                return 1.0, "match"
            # One character off = potential OCR error
            ratio = SequenceMatcher(None, a, b).ratio()
            if ratio >= 0.9:
                return ratio, "close_match"
            return ratio, "mismatch"

        # Generic comparison
        ratio = SequenceMatcher(None, val_a.lower(), val_b.lower()).ratio()
        if ratio >= 0.95:
            return ratio, "match"
        if ratio >= 0.8:
            return ratio, "close_match"
        return ratio, "mismatch"

    def _compare_dates(self, date_a: str, date_b: str) -> tuple[float, str]:
        """Compare dates with flexible format matching."""
        # Normalize separators
        a = date_a.replace("-", "/").replace(".", "/").strip()
        b = date_b.replace("-", "/").replace(".", "/").strip()

        if a == b:
            return 1.0, "match"

        # Try reversing DD/MM/YYYY ↔ YYYY/MM/DD
        parts_a = a.split("/")
        parts_b = b.split("/")

        if len(parts_a) == 3 and len(parts_b) == 3:
            reversed_a = f"{parts_a[2]}/{parts_a[1]}/{parts_a[0]}"
            if reversed_a == b:
                return 0.95, "close_match"

        # Fuzzy match for OCR errors (e.g., 1987 vs 1981)
        ratio = SequenceMatcher(None, a, b).ratio()
        if ratio >= 0.8:
            return ratio, "close_match"

        return ratio, "mismatch"

    def _compare_names(self, name_a: str, name_b: str) -> tuple[float, str]:
        """Compare names with tolerance for case, accents, hyphens."""
        a = self._normalize_name(name_a)
        b = self._normalize_name(name_b)

        if a == b:
            return 1.0, "match"

        # One name contains the other (e.g., "BENALI" vs "BEN ALI")
        if a in b or b in a:
            return 0.95, "close_match"

        # Fuzzy match
        ratio = SequenceMatcher(None, a, b).ratio()
        if ratio >= 0.85:
            return ratio, "close_match"

        return ratio, "mismatch"

    def _compute_overall_score(self, comparisons: list[dict]) -> float:
        """Weighted average of all field comparison scores."""
        if not comparisons:
            return 0.0

        total_weight = sum(c["weight"] for c in comparisons)
        if total_weight == 0:
            return 0.0

        weighted_sum = sum(c["score"] * c["weight"] for c in comparisons)
        return weighted_sum / total_weight

    def _compute_source_score(self, comparisons: list[dict]) -> float:
        """Score for a specific source pair comparison."""
        if not comparisons:
            return 0.0
        return self._compute_overall_score(comparisons)

    @staticmethod
    def _normalize(value) -> str | None:
        """Normalize a field value for comparison."""
        if value is None:
            return None
        s = str(value).strip()
        if not s or s.lower() in ("none", "n/a", ""):
            return None
        return s

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Normalize a name: lowercase, remove accents, collapse spaces."""
        import unicodedata
        name = name.lower().strip()
        name = name.replace("-", " ").replace("'", " ")
        name = " ".join(name.split())
        # Remove accents
        nfkd = unicodedata.normalize("NFKD", name)
        name = "".join(c for c in nfkd if not unicodedata.combining(c))
        return name


class VerificationResult:
    """Result of identity verification."""

    def __init__(
        self,
        score: float,
        comparisons: list[dict],
        anomalies: list[dict],
        doc_vs_form_score: float,
        doc_vs_cnas_score: float | None,
        form_vs_cnas_score: float | None,
    ):
        self.score = score
        self.comparisons = comparisons
        self.anomalies = anomalies
        self.doc_vs_form_score = doc_vs_form_score
        self.doc_vs_cnas_score = doc_vs_cnas_score
        self.form_vs_cnas_score = form_vs_cnas_score
