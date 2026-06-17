"""
Named Entity Recognition (NER) Module — Combined v2.

Extracts structured fields from OCR output using a best-per-field strategy:
- Dates, numéro, nationalité → Regex (84-96% accuracy)
- Nom, prénom, sexe           → Zone-Based spatial extraction (60-78%)
- Nom/prénom arabe            → Zone-Based Arabic detection (54-69%)
- MRZ parsing                 → Fallback for Latin fields when regex/zone fail

Benchmark results on 15 annotated passport images:
    Combined v2: 76.4% overall field accuracy
    vs Hybrid v1 (regex only): 39.4%
    vs Zone-Based only: 50.3%

The approach is designed for identity documents with predictable layouts
(passports, ID cards, driver's licenses). For free-form documents,
a ML-based NER (SpaCy, LayoutLM, DONUT) would be needed.
"""

import re
import numpy as np
from loguru import logger

from app.api.schemas.responses import ExtractedData


class NERExtractor:
    """
    Extracts named entities from OCR output using Combined v2 strategy.

    Two input modes:
    - Simple: pass raw text string (uses regex only)
    - Detailed: pass text + detections with bounding boxes (uses full strategy)

    Usage:
        extractor = NERExtractor()

        # Simple mode (from ocr_engine.extract_text)
        data = extractor.extract(raw_text, doc_type="passeport")

        # Detailed mode (from ocr_engine.extract_text_detailed)
        data = extractor.extract_with_detections(raw_text, detections, image_height)
    """

    # Labels that appear on identity documents, mapped to field names
    FIELD_LABELS = {
        "nom": [
            "surname", "nom", "last name", "family name", "nom de famille",
            "name", "apellido",
        ],
        "prenom": [
            "given name", "given names", "prenom", "prénom", "prénoms",
            "first name", "forename", "nombre",
        ],
        "date_naissance": [
            "date of birth", "date de naissance", "birth date", "born",
            "né le", "née le", "dob",
        ],
        "lieu_naissance": [
            "place of birth", "lieu de naissance", "birthplace", "né à", "née à",
        ],
        "nationalite": [
            "nationality", "nationalité", "nationalite",
        ],
        "numero": [
            "passport no", "passport number", "document no", "numéro",
            "numero", "no.", "n°",
        ],
        "date_expiration": [
            "date of expiry", "expiry date", "date d'expiration",
            "valid until", "expires",
        ],
        "date_emission": [
            "date of issue", "issue date", "date de délivrance",
            "date d'émission", "issued",
        ],
        "sexe": ["sex", "sexe", "gender", "genre"],
    }

    # Nationality code to full name mapping (ICAO 3-letter codes)
    NATIONALITY_MAP = {
        "ARE": "United Arab Emirates", "DZA": "Algeria", "FRA": "France",
        "GBR": "United Kingdom", "USA": "United States", "MAR": "Morocco",
        "TUN": "Tunisia", "SAU": "Saudi Arabia", "EGY": "Egypt",
        "JOR": "Jordan", "LBN": "Lebanon", "IRQ": "Iraq",
        "LBY": "Libya", "SYR": "Syria", "QAT": "Qatar",
        "KWT": "Kuwait", "BHR": "Bahrain", "OMN": "Oman",
        "YEM": "Yemen", "SDN": "Sudan", "MRT": "Mauritania",
    }

    def __init__(self):
        pass

    # ================================================================
    # PUBLIC API
    # ================================================================

    def extract(self, text: str, doc_type: str = "carte_identite") -> ExtractedData:
        """
        Extract fields from raw OCR text (regex-only mode).
        Use this when you only have the text string without bounding boxes.
        """
        if not text or not text.strip():
            logger.warning("Empty text provided to NER extractor")
            return ExtractedData()

        fields = self._extract_regex(text)
        return self._build_extracted_data(fields)

    def extract_with_detections(
        self,
        text: str,
        detections: list[dict],
        image_height: int,
    ) -> ExtractedData:
        """
        Extract fields using the full Combined v2 strategy.
        Requires OCR detections with bounding boxes and y_pct positions.

        Args:
            text: Full OCR text (merged from all detections).
            detections: List of dicts with keys: text, bbox, conf, lang, y_pct.
            image_height: Image height in pixels (for zone calculation).

        Returns:
            ExtractedData with all recognized fields.
        """
        if not text or not detections:
            logger.warning("Empty input for detailed NER extraction")
            return ExtractedData()

        fields = self._extract_combined_v2(text, detections)

        logger.debug(
            f"NER extracted {len(fields)} fields: {list(fields.keys())}"
        )
        return self._build_extracted_data(fields)

    # ================================================================
    # COMBINED V2: BEST-PER-FIELD STRATEGY
    # ================================================================

    def _extract_combined_v2(self, text: str, detections: list[dict]) -> dict:
        """
        Combined v2 NER — selects the best extraction method per field:
        - Names: zone-based (y=50-55%)
        - Arabic: zone-based Arabic detections
        - Dates/numero/nationalite: regex
        - MRZ: fallback verification
        """
        result = {}

        # --- NAMES: Zone-Based (best for names at 72-78%) ---
        nom, prenom, _ = self._extract_name_from_zone(detections)
        if nom:
            result["nom"] = nom
        if prenom:
            result["prenom"] = prenom

        # --- ARABIC NAMES: Zone-Based Arabic ---
        nom_ar, prenom_ar = self._extract_arabic_name(detections)
        if nom_ar:
            result["nom_arabe"] = nom_ar
        if prenom_ar:
            result["prenom_arabe"] = prenom_ar

        # --- DATES: Regex with smart emission/expiration sorting ---
        dates = re.findall(r"\b(\d{2}/\d{2}/\d{4})\b", text)
        # Deduplicate preserving order
        seen = set()
        unique_dates = []
        for d in dates:
            if d not in seen:
                seen.add(d)
                unique_dates.append(d)
        dates = unique_dates

        if len(dates) >= 1:
            result["date_naissance"] = dates[0]

        if len(dates) >= 3:
            other_dates = dates[1:]
            try:
                sorted_dates = sorted(
                    other_dates, key=lambda d: int(d.split("/")[-1])
                )
                result["date_emission"] = sorted_dates[0]
                result["date_expiration"] = sorted_dates[-1]
            except (ValueError, IndexError):
                result["date_emission"] = dates[1]
                result["date_expiration"] = dates[2]
        elif len(dates) == 2:
            result["date_expiration"] = dates[1]

        # --- NUMERO: Regex ---
        num_match = re.search(r"\b([A-Z]\d{2}[A-Z0-9]\d{4,6})\b", text)
        if num_match:
            result["numero"] = num_match.group(1)

        # --- NATIONALITE: Regex ---
        nat_match = re.search(
            r"(?:national(?:ity|ité))[\s:]*([A-Za-zÀ-ü\s]{3,30})",
            text,
            re.IGNORECASE,
        )
        if nat_match:
            nat_value = nat_match.group(1).strip()
            for stop_word in ["Date", "Sex", "Place", "Birth"]:
                if stop_word in nat_value:
                    nat_value = nat_value[: nat_value.index(stop_word)].strip()
            if len(nat_value) > 2:
                result["nationalite"] = nat_value

        # --- SEXE: Zone-Based (better than regex at 60% vs 7%) ---
        sexe = self._extract_sex_from_zone(detections)
        if sexe:
            result["sexe"] = sexe
        else:
            sex_match = re.search(r"\bSex[\s:]*([MF])\b", text, re.IGNORECASE)
            if sex_match:
                result["sexe"] = sex_match.group(1).upper()

        # --- LIEU DE NAISSANCE: Zone-Based ---
        lieu = self._find_value_after_label(
            detections, ["Place of Birth", "Lieu de naissance"], 57, 62
        )
        if lieu:
            result["lieu_naissance"] = lieu

        # --- MRZ FALLBACK: fill gaps ---
        mrz = self._extract_from_mrz(detections)
        for field, value in mrz.items():
            if field not in result and value:
                result[field] = value

        return result

    # ================================================================
    # ZONE-BASED EXTRACTION
    # ================================================================

    def _get_detections_in_zone(
        self, detections: list[dict], y_min: float, y_max: float, lang: str = None
    ) -> list[dict]:
        """Get detections within a vertical zone, sorted by y position."""
        filtered = [
            d for d in detections
            if y_min <= d.get("y_pct", 0) <= y_max
            and (lang is None or d.get("lang") == lang)
        ]
        return sorted(filtered, key=lambda d: d.get("y_pct", 0))

    def _extract_name_from_zone(self, detections: list[dict]):
        """
        Extract full name from the name zone (y=50-56%).
        Looks for ALL CAPS text that isn't a label.
        """
        name_zone = self._get_detections_in_zone(detections, 50, 56, lang="fr")

        full_name = None
        for det in name_zone:
            text = det["text"].strip()
            if (
                len(text) > 3
                and text.upper() == text
                and any(c.isalpha() for c in text)
                and "name" not in text.lower()
                and "passport" not in text.lower()
            ):
                full_name = text
                break

        if not full_name:
            return None, None, None

        parts = full_name.split()
        if len(parts) >= 2:
            hyphenated = [p for p in parts if "-" in p]
            if hyphenated:
                nom = hyphenated[0]
                prenom = " ".join(p for p in parts if p != nom)
            else:
                prenom = parts[0]
                nom = " ".join(parts[1:])
            return nom, prenom, full_name
        return full_name, None, full_name

    def _extract_arabic_name(self, detections: list[dict]):
        """Extract Arabic name from the name zone (y=50-56%, lang=ar)."""
        ar_dets = self._get_detections_in_zone(detections, 50, 56, lang="ar")

        arabic_names = []
        for det in ar_dets:
            text = det["text"].strip()
            has_arabic = any("\u0600" <= c <= "\u06FF" for c in text)
            is_label = any(
                kw in text.lower() for kw in ["names", "name", "passport", "الإسم"]
            )
            if has_arabic and not is_label and len(text) > 1:
                arabic_names.append(text)

        if len(arabic_names) >= 2:
            return arabic_names[0], arabic_names[1]
        elif len(arabic_names) == 1:
            return arabic_names[0], None
        return None, None

    def _extract_sex_from_zone(self, detections: list[dict]) -> str | None:
        """Find M or F near the Sex label in the details zone."""
        sex_dets = self._get_detections_in_zone(detections, 56, 60, lang="fr")
        for det in sex_dets:
            if det["text"].strip() in ("M", "F"):
                return det["text"].strip()
        return None

    def _find_value_after_label(
        self,
        detections: list[dict],
        label_keywords: list[str],
        y_min: float,
        y_max: float,
    ) -> str | None:
        """Find a value that appears near a label keyword in a zone."""
        zone_dets = self._get_detections_in_zone(detections, y_min, y_max, lang="fr")

        all_labels = [
            kw for kws in self.FIELD_LABELS.values() for kw in kws
        ] + ["type", "code", "passport", "date", "sex", "place", "birth",
             "nationality", "expiry", "issue", "authority", "holder",
             "signature", "names"]

        for det in zone_dets:
            text_lower = det["text"].lower().strip()
            for keyword in label_keywords:
                if keyword.lower() in text_lower:
                    label_y = det["y_pct"]
                    candidates = []
                    for other in zone_dets:
                        if other is det:
                            continue
                        if len(other["text"].strip()) < 2:
                            continue
                        is_label = any(lbl.lower() in other["text"].lower() for lbl in all_labels)
                        if is_label:
                            continue
                        dy = other["y_pct"] - label_y
                        if -0.5 < dy < 3.5:
                            candidates.append(other)
                    if candidates:
                        best = max(candidates, key=lambda c: c["conf"])
                        return best["text"].strip()
        return None

    # ================================================================
    # MRZ PARSING (fallback)
    # ================================================================

    def _extract_from_mrz(self, detections: list[dict]) -> dict:
        """Parse MRZ lines as fallback for fields not found by other methods."""
        mrz_texts = []
        for det in detections:
            if det.get("y_pct", 0) > 60 and len(det["text"].strip()) > 15:
                count = det["text"].count("<") + det["text"].count("K")
                if count >= 3:
                    mrz_texts.append(det)

        mrz_texts.sort(key=lambda d: d.get("y_pct", 0))

        if len(mrz_texts) < 2:
            return {}

        line1 = self._clean_mrz(mrz_texts[0]["text"])
        line2 = self._clean_mrz(mrz_texts[1]["text"])

        result = {}

        # Line 1: names
        if len(line1) > 10:
            start = 5
            if "P<" in line1[:5]:
                start = line1.index("P") + 5
            names_section = line1[start:].rstrip("<")
            if "<<" in names_section:
                parts = names_section.split("<<", 1)
                surname = parts[0].replace("<", " ").strip()
                given = parts[1].replace("<", " ").strip() if len(parts) > 1 else ""
                if surname and len(surname) > 1:
                    result["nom"] = surname
                if given and len(given) > 1:
                    result["prenom"] = given

        # Line 2: structured fields
        if len(line2) > 27:
            passport_no = line2[0:9].replace("<", "").strip()
            if passport_no and len(passport_no) >= 5:
                result["numero"] = passport_no

            dob = line2[13:19]
            if dob.isdigit() and len(dob) == 6:
                yy, mm, dd = int(dob[:2]), dob[2:4], dob[4:6]
                year = 1900 + yy if yy > 30 else 2000 + yy
                result["date_naissance"] = f"{dd}/{mm}/{year}"

            if len(line2) > 20 and line2[20] in ("M", "F"):
                result["sexe"] = line2[20]

            exp = line2[21:27]
            if exp.isdigit() and len(exp) == 6:
                yy, mm, dd = int(exp[:2]), exp[2:4], exp[4:6]
                year = 1900 + yy if yy > 30 else 2000 + yy
                result["date_expiration"] = f"{dd}/{mm}/{year}"

            nat_code = line2[10:13].replace("<", "")
            if nat_code and len(nat_code) == 3:
                result["nationalite"] = self.NATIONALITY_MAP.get(nat_code, nat_code)

        return result

    @staticmethod
    def _clean_mrz(text: str) -> str:
        """Clean OCR artifacts in MRZ text."""
        text = text.replace(" ", "")
        for char in "Kk|{}()[]«»~^":
            text = text.replace(char, "<")
        cleaned = "".join(c for c in text if c.isalnum() or c == "<")
        return cleaned.upper()

    # ================================================================
    # REGEX EXTRACTION (simple mode)
    # ================================================================

    def _extract_regex(self, text: str) -> dict:
        """Regex-only extraction for simple mode (no detections)."""
        result = {}

        dates = re.findall(r"\b(\d{2}[/\-\.]\d{2}[/\-\.]\d{4})\b", text)
        dates += re.findall(r"\b(\d{4}[/\-\.]\d{2}[/\-\.]\d{2})\b", text)

        seen = set()
        unique_dates = []
        for d in dates:
            if d not in seen:
                seen.add(d)
                unique_dates.append(d)

        if len(unique_dates) >= 1:
            result["date_naissance"] = self._normalize_date(unique_dates[0])
        if len(unique_dates) >= 3:
            others = unique_dates[1:]
            try:
                sorted_d = sorted(others, key=lambda d: int(d.replace("/", "").replace("-", "").replace(".", "")[-4:]))
                result["date_emission"] = self._normalize_date(sorted_d[0])
                result["date_expiration"] = self._normalize_date(sorted_d[-1])
            except (ValueError, IndexError):
                pass
        elif len(unique_dates) == 2:
            result["date_expiration"] = self._normalize_date(unique_dates[1])

        sex_match = re.search(r"(?:sex[e]?)[\s:]*([MFmf])\b", text, re.IGNORECASE)
        if sex_match:
            result["sexe"] = sex_match.group(1).upper()

        num_match = re.search(r"\b([A-Z]\d{2}[A-Z0-9]\d{4,6})\b", text)
        if not num_match:
            num_match = re.search(r"\b([A-Z0-9]{2,3}\d{5,8})\b", text)
        if num_match:
            result["numero"] = num_match.group(1)

        nat_match = re.search(
            r"(?:national(?:ity|ité)|citoyenneté)[\s:]*([A-Za-zÀ-ü\s]{3,30})",
            text, re.IGNORECASE,
        )
        if nat_match:
            result["nationalite"] = nat_match.group(1).strip()

        label_nom = re.search(r"(?:Nom|NOM|Surname)[\s:]*([A-ZÀ-Ü\s\-']{2,30})", text)
        if label_nom:
            result["nom"] = label_nom.group(1).strip()

        label_prenom = re.search(
            r"(?:Prénom|PRENOM|Given\s+name)[\s:]*([A-ZÀ-Üa-zà-ü\s\-']{2,30})", text
        )
        if label_prenom:
            result["prenom"] = label_prenom.group(1).strip()

        return result

    # ================================================================
    # HELPERS
    # ================================================================

    @staticmethod
    def _normalize_date(date_str: str) -> str:
        """Normalize date separators to /."""
        return date_str.replace("-", "/").replace(".", "/")

    @staticmethod
    def _build_extracted_data(fields: dict) -> ExtractedData:
        """Convert dict to ExtractedData, with normalization."""
        return ExtractedData(
            nom=fields.get("nom", "").strip().upper() if fields.get("nom") else None,
            prenom=fields.get("prenom", "").strip().title() if fields.get("prenom") else None,
            date_naissance=fields.get("date_naissance"),
            numero_identite=fields.get("numero"),
            nationalite=fields.get("nationalite", "").strip().title() if fields.get("nationalite") else None,
            date_expiration=fields.get("date_expiration"),
            lieu_naissance=fields.get("lieu_naissance", "").strip().title() if fields.get("lieu_naissance") else None,
            sexe=fields.get("sexe"),
        )
