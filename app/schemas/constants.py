"""Domain constants and user-facing labels."""

from __future__ import annotations

STATUS_DRAFT = "draft"
STATUS_NEEDS_REVIEW = "needs_review"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"

ENTITY_STATUSES = (STATUS_DRAFT, STATUS_NEEDS_REVIEW, STATUS_APPROVED, STATUS_REJECTED)
REFERENCE_STATUSES = (STATUS_NEEDS_REVIEW, STATUS_APPROVED, STATUS_REJECTED)

ENTITY_TYPE_SERIES = "series"
ENTITY_TYPE_CHARACTER = "character"
ENTITY_TYPE_LOCATION = "location"
ENTITY_TYPE_PROP = "prop"

CHARACTER_ROLES: dict[str, str] = {
    "master": "Master ταυτότητα",
    "front": "Πρόσωπο - μπροστά",
    "left": "Πρόσωπο - αριστερά",
    "right": "Πρόσωπο - δεξιά",
    "three_quarter": "Πρόσωπο - 3/4",
    "full_body": "Ολόσωμη φιγούρα",
    "expression:joy": "Έκφραση - χαρά",
    "expression:anger": "Έκφραση - θυμός",
    "expression:surprise": "Έκφραση - έκπληξη",
    "expression:irony": "Έκφραση - ειρωνεία",
    "expression:fear": "Έκφραση - φόβος",
    "pose:standing": "Στάση - όρθιος",
    "pose:sitting": "Στάση - καθιστός",
    "pose:walking": "Στάση - περπάτημα",
    "pose:driving": "Στάση - οδήγηση",
}

LOCATION_ROLES: dict[str, str] = {
    "master": "Master τοποθεσία",
    "front": "Μπροστινή όψη",
    "side": "Πλαϊνή όψη",
    "rear": "Πίσω όψη",
    "three_quarter": "Όψη 3/4",
    "interior": "Εσωτερικό",
    "driver_view": "Θέση οδηγού",
    "windshield": "Μέσα από παρμπρίζ",
    "wide": "Ευρύ πλάνο",
}

PROP_ROLES: dict[str, str] = {
    "master": "Master αντικείμενο",
    "front": "Μπροστινή όψη",
    "side": "Πλαϊνή όψη",
    "detail": "Λεπτομέρεια",
}

LOCATION_TYPES: dict[str, str] = {
    "house": "Σπίτι",
    "apartment": "Διαμέρισμα",
    "street": "Δρόμος",
    "car": "Αυτοκίνητο",
    "shop": "Κατάστημα",
    "office": "Γραφείο",
    "park": "Πάρκο",
    "other": "Άλλο",
}

PROP_TYPES: dict[str, str] = {
    "clothing": "Ρούχο",
    "accessory": "Αξεσουάρ",
    "object": "Αντικείμενο",
    "vehicle": "Όχημα",
    "other": "Άλλο",
}

ROLE_LABELS: dict[str, str] = {
    **CHARACTER_ROLES,
    "master_archived": "Παλιό master",
    "variation": "Παραλλαγή εικόνας",
    **{f"location:{key}": label for key, label in LOCATION_ROLES.items()},
    **{f"prop:{key}": label for key, label in PROP_ROLES.items()},
}


def role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role)


def roles_for_entity(entity_type: str) -> dict[str, str]:
    if entity_type == "character":
        return CHARACTER_ROLES
    if entity_type == "location":
        return LOCATION_ROLES
    if entity_type == "prop":
        return PROP_ROLES
    return {"master": "Master"}

ISSUE_NOTE = (
    "Οι βαθμολογίες consistency είναι εκτιμήσεις και χρειάζονται βαθμονόμηση "
    "πριν χρησιμοποιηθούν ως κριτήριο αυτόματης έγκρισης."
)
