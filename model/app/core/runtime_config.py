"""
Mutable runtime configuration for the ML pipeline.

Initialized from environment settings at startup. Updated in-memory when
the admin pushes new weights/thresholds via PUT /api/v1/config.
No service restart required.
"""

import threading
from app.config import settings


class RuntimeConfig:
    """Thread-safe, in-memory config store updated at runtime by the admin."""

    def __init__(self):
        self._lock = threading.Lock()
        self._scoring_weights = {
            "face_match":             settings.WEIGHT_FACE_MATCH,
            "identity_verification":  settings.WEIGHT_IDENTITY_VERIFICATION,
            "field_completeness":     settings.WEIGHT_FIELD_COMPLETENESS,
            "document_quality":       settings.WEIGHT_DOCUMENT_QUALITY,
            "classification":         settings.WEIGHT_CLASSIFICATION,
        }
        self._field_weights = {
            "nom":              settings.WEIGHT_FIELD_NOM,
            "prenom":           settings.WEIGHT_FIELD_PRENOM,
            "date_naissance":   settings.WEIGHT_FIELD_DATE_NAISSANCE,
            "numero_identite":  settings.WEIGHT_FIELD_NUMERO_IDENTITE,
            "nationalite":      settings.WEIGHT_FIELD_NATIONALITE,
            "sexe":             settings.WEIGHT_FIELD_SEXE,
            "date_expiration":  settings.WEIGHT_FIELD_DATE_EXPIRATION,
            "lieu_naissance":   settings.WEIGHT_FIELD_LIEU_NAISSANCE,
            "adresse":          settings.WEIGHT_FIELD_ADRESSE,
        }
        self._thresholds = {
            "auto_validation": settings.AUTO_VALIDATION_THRESHOLD,
            "auto_rejection":  settings.AUTO_REJECTION_THRESHOLD,
            "face_match":      settings.FACE_MATCH_THRESHOLD,
        }

    @property
    def scoring_weights(self) -> dict:
        with self._lock:
            return dict(self._scoring_weights)

    @property
    def field_weights(self) -> dict:
        with self._lock:
            return dict(self._field_weights)

    @property
    def thresholds(self) -> dict:
        with self._lock:
            return dict(self._thresholds)

    def update(self, payload: dict) -> None:
        """Apply a partial config update. Unknown keys are ignored."""
        with self._lock:
            mapping = {
                # Scoring weights
                "poidsCorrespondanceFaciale": ("_scoring_weights", "face_match"),
                "poidsVerificationIdentite":  ("_scoring_weights", "identity_verification"),
                "poidsCompletude":            ("_scoring_weights", "field_completeness"),
                "poidsQualiteDocument":       ("_scoring_weights", "document_quality"),
                "poidsClassification":        ("_scoring_weights", "classification"),
                # Identity field weights
                "poidsChampNom":              ("_field_weights", "nom"),
                "poidsChampPrenom":           ("_field_weights", "prenom"),
                "poidsChampDateNaissance":    ("_field_weights", "date_naissance"),
                "poidsChampNumeroIdentite":   ("_field_weights", "numero_identite"),
                "poidsChampNationalite":      ("_field_weights", "nationalite"),
                "poidsChampSexe":             ("_field_weights", "sexe"),
                "poidsChampDateExpiration":   ("_field_weights", "date_expiration"),
                "poidsChampLieuNaissance":    ("_field_weights", "lieu_naissance"),
                "poidsChampAdresse":          ("_field_weights", "adresse"),
                # Thresholds
                "seuilValidationAuto":        ("_thresholds", "auto_validation"),
                "seuilRejetAuto":             ("_thresholds", "auto_rejection"),
                "seuilSimilariteFaciale":     ("_thresholds", "face_match"),
            }
            for key, value in payload.items():
                if key in mapping and isinstance(value, (int, float)):
                    store_attr, field = mapping[key]
                    getattr(self, store_attr)[field] = float(value)

    def snapshot(self) -> dict:
        """Return the full current config for GET /config."""
        with self._lock:
            return {
                # Scoring weights
                "poidsCorrespondanceFaciale": self._scoring_weights["face_match"],
                "poidsVerificationIdentite":  self._scoring_weights["identity_verification"],
                "poidsCompletude":            self._scoring_weights["field_completeness"],
                "poidsQualiteDocument":       self._scoring_weights["document_quality"],
                "poidsClassification":        self._scoring_weights["classification"],
                # Identity field weights
                "poidsChampNom":              self._field_weights["nom"],
                "poidsChampPrenom":           self._field_weights["prenom"],
                "poidsChampDateNaissance":    self._field_weights["date_naissance"],
                "poidsChampNumeroIdentite":   self._field_weights["numero_identite"],
                "poidsChampNationalite":      self._field_weights["nationalite"],
                "poidsChampSexe":             self._field_weights["sexe"],
                "poidsChampDateExpiration":   self._field_weights["date_expiration"],
                "poidsChampLieuNaissance":    self._field_weights["lieu_naissance"],
                "poidsChampAdresse":          self._field_weights["adresse"],
                # Thresholds
                "seuilValidationAuto":        self._thresholds["auto_validation"],
                "seuilRejetAuto":             self._thresholds["auto_rejection"],
                "seuilSimilariteFaciale":     self._thresholds["face_match"],
            }


# Module-level singleton — import this in scoring.py, identity_verifier.py, and the config route
runtime_config = RuntimeConfig()