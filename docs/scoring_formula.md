# Formule de Décision — Pipeline E-Chifa

## 1. Score Global

Le score global est une **moyenne pondérée** de 5 composantes :

$$S_{global} = \sum_{i=1}^{5} w_i \cdot s_i$$

Où chaque $s_i \in [0, 1]$ et $\sum w_i = 1.0$

---

## 2. Les 5 Composantes

| Composante | Poids $w_i$ | Valeur $s_i$ | Pourquoi ce poids |
|---|---|---|---|
| **Face match** | **30%** | Score ArcFace (cosine similarity) entre selfie, document et CNAS | C'est la vérification biométrique — la preuve la plus forte que c'est la bonne personne |
| **Vérification d'identité** | **30%** | Cohérence entre données extraites / formulaire / CNAS | Détecte la fraude documentaire et les erreurs de saisie |
| **Complétude des champs** | **15%** | $\frac{\text{champs extraits}}{\text{8 champs attendus}}$ | Un document illisible ou mal présenté doit être examiné manuellement |
| **Qualité du document** | **15%** | Confiance du classificateur − pénalités anomalies | Un document de mauvaise qualité ou mal classifié nécessite vérification |
| **Classification** | **10%** | Confiance brute du MobileNetV3 | Vérification secondaire que c'est bien un document d'identité valide |

---

## 3. Calcul de la Qualité du Document

$$s_{qualite} = \max\left(0,\ s_{classification} - 0.15 \times n_{critiques} - 0.05 \times n_{moyennes}\right)$$

- $n_{critiques}$ : nombre d'anomalies de sévérité haute (ex : visage non concordant, type de document invalide)
- $n_{moyennes}$ : nombre d'anomalies de sévérité moyenne (ex : type déclaré ≠ type prédit, qualité photo faible)

---

## 4. Vérification d'Identité — Détail par Champ

Le score de vérification est lui-même une moyenne pondérée par champ :

$$s_{verif} = \frac{\sum_{j} w_j \cdot \bar{s}_j}{\sum_j w_j}$$

Avec $\bar{s}_j = \frac{s_{doc \leftrightarrow form} + s_{doc \leftrightarrow cnas}}{2}$ pour chaque champ.

### Poids par champ

| Champ | Poids $w_j$ | Méthode de comparaison |
|---|---|---|
| nom | 20% | Normalisation (accents, tirets, casse) + SequenceMatcher ≥ 0.85 |
| date_naissance | 20% | Normalisation séparateurs (/, -, .) + comparaison exacte |
| prenom | 15% | Même logique que nom |
| numero_identite | 15% | Suppression espaces/tirets + SequenceMatcher ≥ 0.90 |
| sexe | 10% | Comparaison stricte M/F |
| complétude champs | 15% | Fraction de champs renseignés |
| nationalite | 5% | Fuzzy match |
| date_expiration | 5% | Normalisation séparateurs |

### Statuts de similarité

| Statut | Score $s$ | Condition |
|---|---|---|
| `match` | 1.0 | Identique après normalisation |
| `close_match` | [0.85, 1.0[ | Légère variation (OCR, casse) |
| `mismatch` | < 0.85 | Incohérence significative |
| `one_missing` | 0.5 | Champ absent dans une source |

---

## 5. Règle de Décision

$$\text{décision} = \begin{cases} \textbf{validée automatiquement} & \text{si } S_{global} \geq \tau_{val} \text{ ET } n_{critiques} = 0 \\ \textbf{rejetée automatiquement} & \text{si } S_{global} < \tau_{rej} \\ \textbf{attente traitement manuel} & \text{sinon, OU si } n_{critiques} \geq 2 \end{cases}$$

---

## 6. Paramètres Configurables par l'Administrateur

Tous les seuils sont définis dans `model/app/config.py` et modifiables
via variables d'environnement (fichier `.env`) sans toucher au code.

```
AUTO_VALIDATION_THRESHOLD   = 0.85  # Seuil de validation automatique
AUTO_REJECTION_THRESHOLD    = 0.30  # Seuil de rejet automatique
FACE_MATCH_THRESHOLD        = 0.17  # Seuil de matching facial (ArcFace)
CLASSIFICATION_CONFIDENCE   = 0.85  # Seuil de confiance classification
FACE_DETECTION_CONFIDENCE   = 0.95  # Seuil de détection de visage
```

---

## 7. Justification des Seuils

### Seuil de validation — 0.85

Un score de 0.85 exige que les composantes critiques soient toutes élevées.
Exemple d'un dossier parfait :

| Composante | Valeur | Poids | Contribution |
|---|---|---|---|
| Face match | 0.95 | 30% | 0.285 |
| Vérification | 1.00 | 30% | 0.300 |
| Complétude | 1.00 | 15% | 0.150 |
| Qualité | 0.90 | 15% | 0.135 |
| Classification | 0.95 | 10% | 0.095 |
| **Total** | | | **0.965** |

### Seuil de rejet — 0.30

Un score inférieur à 0.30 indique un échec sur plusieurs composantes majeures
simultanément (face mismatch + données incohérentes), représentant soit une
fraude avérée, soit un dossier totalement illisible.

### Zone de traitement manuel — [0.30, 0.85[

Volontairement large pour la v1. L'objectif du cahier des charges est
≥ 90% de validation automatique — ce seuil sera affiné par l'administrateur
après observation du comportement réel sur les dossiers CNAS.

### Seuil face match — 0.17

Déterminé empiriquement sur le benchmark MIDV-500 + LFW :

- **AUC = 1.000**, accuracy = 99.6% (250 paires)
- Score moyen paires positives (même personne) : ~0.92
- Score moyen paires négatives (personnes différentes) : ~0.05
- Seuil optimal maximisant la séparation : **0.17**

L'administrateur peut l'ajuster à la hausse (plus strict) si le taux
de faux positifs est trop élevé en production.

---

## 8. Exemple de Calcul Complet

**Dossier avec légère erreur OCR sur le prénom :**

```
face_match_score       = 0.89   (visages concordants)
verification_score     = 0.78   (prénom OCR: "AHIMED" vs "AHMED")
field_completeness     = 7/8    = 0.875
document_quality       = 0.90   (classification 0.92, 1 anomalie medium)
classification_conf    = 0.92

S_global = 0.89×0.30 + 0.78×0.30 + 0.875×0.15 + 0.90×0.15 + 0.92×0.10
         = 0.267 + 0.234 + 0.131 + 0.135 + 0.092
         = 0.859

Anomalies critiques : 0
Décision : 0.859 >= 0.85 ET 0 critique → VALIDÉE AUTOMATIQUEMENT
```

**Dossier avec visage non concordant :**

```
face_match_score       = 0.09   (visages différents)
verification_score     = 0.85   (données cohérentes)
field_completeness     = 8/8    = 1.00
document_quality       = 0.75   (0.90 - 1 anomalie critique×0.15)
classification_conf    = 0.90

S_global = 0.09×0.30 + 0.85×0.30 + 1.00×0.15 + 0.75×0.15 + 0.90×0.10
         = 0.027 + 0.255 + 0.150 + 0.113 + 0.090
         = 0.635

Anomalies critiques : 1 (face_match)
Décision : 0.635 < 0.85 ET 1 critique → EN ATTENTE TRAITEMENT MANUEL
```
