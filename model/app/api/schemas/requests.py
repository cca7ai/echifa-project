"""
Request schemas for the verification endpoint.

These define exactly what the Spring Boot backend must send
when calling the ML service for identity verification.
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class DocumentType(str, Enum):
    """Supported identity document types."""
    CARTE_IDENTITE = "carte_identite"
    PASSEPORT = "passeport"
    PERMIS_CONDUIRE = "permis_conduire"

class FormData(BaseModel):
    """
    Data submitted by the insured person in the e-Chifa application form.
    Used for cross-validation against extracted document data.
    """
    nom_latin: str = Field(..., description="Nom de famille déclaré (en français ou en anglais)")
    prenom_latin: str = Field(..., description="Prénom déclaré (en français ou en anglais)")
    nom_arabe: str = Field(..., description="Nom de famille déclaré (en arabe)")
    prenom_arabe: str = Field(..., description="Prénom déclaré (en arabe)")
    date_naissance: str = Field(..., description="Date de naissance (YYYY-MM-DD)")
    numero_identite: Optional[str] = Field(None, description="Numéro du document d'identité")
    nationalite: Optional[str] = Field(None, description="Nationalité")
    adresse: Optional[str] = Field(None, description="Adresse")
    numero_affiliation: str = Field(..., description="Numéro d'affiliation CNAS")


class CNASData(BaseModel):
    """
    Reference data from the CNAS database.
    Used as ground truth for identity verification.
    """
    nom_latin: str
    prenom_latin: str
    nom_arabe: str
    prenom_arabe: str
    date_naissance: str
    numero_affiliation: str
    photo_url: Optional[str] = Field(None, description="URL de la photo existante dans la base CNAS")
    statut: Optional[str] = Field(None, description="Statut de l'assuré")


class VerificationRequest(BaseModel):
    """
    Complete verification request payload.

    The backend sends this when a new e-Chifa application needs AI verification.
    All images are sent as base64-encoded strings to avoid file system coupling.
    """
    dossier_id: str = Field(..., description="Identifiant unique du dossier")
    photo_base64: str = Field(..., description="Photo d'identité de l'assuré (base64)")
    document_base64: str = Field(..., description="Document d'identité scanné (base64)")
    declared_document_type: DocumentType = Field(
        ..., description="Type de document sélectionné par l'assuré"
    )
    form_data: FormData
    cnas_data: CNASData

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "dossier_id": "DOS-2025-000001",
                    "photo_base64": "<base64_encoded_image>",
                    "document_base64": "<base64_encoded_document>",
                    "declared_document_type": "carte_identite",
                    "form_data": {
                        "nom": "BENALI",
                        "prenom": "Ahmed",
                        "date_naissance": "1990-05-15",
                        "numero_identite": "123456789",
                        "numero_affiliation": "AFF-001234",
                    },
                    "cnas_data": {
                        "nom": "BENALI",
                        "prenom": "Ahmed",
                        "date_naissance": "1990-05-15",
                        "numero_affiliation": "AFF-001234",
                    },
                }
            ]
        }
    }
