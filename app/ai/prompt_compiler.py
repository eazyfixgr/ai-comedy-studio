"""Prompt compiler: turns studio data into structured production prompts.

Prompts are written in English because image models handle English best; the
studio data itself stays in the user's language.
"""

from __future__ import annotations

from app.database.models import Character, Location, Prop, Series
from app.schemas.constants import LOCATION_TYPES

DEFAULT_STYLE = (
    "Low-poly 3D cartoon style. Consistent proportions, simple readable geometry, "
    "clean shapes, bright natural daylight, cinematic but playful mood."
)

BASE_CONSTRAINTS = [
    "Keep the approved identity of every referenced character exactly as shown.",
    "Do not add, remove or replace characters unless the instruction explicitly asks.",
    "Do not change outfits, colors, hair or facial features of referenced characters.",
    "Preserve the referenced location layout, furniture, vehicle model and colors.",
    "No text, subtitles, captions, logos or watermarks in the image.",
    "Single clean composition with readable silhouettes; no collage and no split panels.",
]

CHARACTER_ROLE_INSTRUCTIONS = {
    "master": (
        "Create a clean character concept illustration: the full character standing in "
        "a relaxed neutral pose, facing the camera, on a simple neutral studio background."
    ),
    "front": "Head-and-shoulders portrait, facing the camera directly, neutral expression.",
    "left": "Head-and-shoulders portrait in left profile view, neutral expression.",
    "right": "Head-and-shoulders portrait in right profile view, neutral expression.",
    "three_quarter": "Head-and-shoulders portrait at a three-quarter angle, neutral expression.",
    "full_body": "Full body view, neutral standing pose, arms relaxed, entire body visible.",
    "expression:joy": "Expressive portrait, happy joyful expression, same face identity.",
    "expression:anger": "Expressive portrait, angry annoyed expression, same face identity.",
    "expression:surprise": "Expressive portrait, surprised wide-eyed expression, same face identity.",
    "expression:irony": "Expressive portrait, ironic smirk, skeptical eyebrow, same face identity.",
    "expression:fear": "Expressive portrait, worried fearful expression, same face identity.",
    "pose:standing": "Full body, standing upright, natural relaxed posture.",
    "pose:sitting": "Full body, sitting on a simple chair, natural posture.",
    "pose:walking": "Full body, mid-step walking pose, natural movement.",
    "pose:driving": "Seated in a car driver position, both hands on the steering wheel.",
}

LOCATION_ROLE_INSTRUCTIONS = {
    "master": "Establish the definitive master view of this location.",
    "front": "Front view of the location, showing its main facade or main side.",
    "side": "Side view of the same location, identical design and colors.",
    "rear": "Rear view of the same location, identical design and colors.",
    "three_quarter": "Three-quarter view of the same location, identical design.",
    "interior": "Interior view of the location, showing the room layout and furniture.",
    "driver_view": "Interior view from the driver's seat, dashboard and steering wheel visible.",
    "windshield": "View from inside the vehicle through the windshield toward the road.",
    "wide": "Wide establishing shot of the location in its environment.",
}

PROP_ROLE_INSTRUCTIONS = {
    "master": "Create a clean product-style master image of the object on a neutral background.",
    "front": "Front view of the same object, identical design and colors.",
    "side": "Side view of the same object, identical design and colors.",
    "detail": "Close-up detail view of the same object, identical design and materials.",
}

LOCATION_TYPE_HINTS = {
    "car": (
        "This is a recurring car. Its make, model, proportions, body color, wheels, "
        "windows, headlights and interior layout must stay identical in every shot."
    ),
    "house": (
        "This is a recurring home. Architecture, room layout, doors, windows, furniture "
        "and decor must stay identical across angles and episodes."
    ),
    "apartment": (
        "This is a recurring apartment. Room layout, furniture, windows and decor must "
        "stay identical across angles and episodes."
    ),
    "street": "This is a recurring street. Buildings, signs without readable text and layout must stay consistent.",
    "shop": "This is a recurring shop. Shelves, counter, signage shapes and layout must stay consistent.",
    "office": "This is a recurring office. Desks, chairs, windows and layout must stay consistent.",
    "park": "This is a recurring park. Paths, trees, benches and layout must stay consistent.",
}


def _bullets(items: list[str], fallback: str = "—") -> str:
    cleaned = [str(item).strip() for item in items if str(item).strip()]
    if not cleaned:
        return fallback
    return "\n".join(f"- {item}" for item in cleaned)


def _series_style(series: Series | None) -> str:
    parts: list[str] = []
    if series and series.style_prompt.strip():
        parts.append(series.style_prompt.strip())
    if series and series.color_palette.strip():
        parts.append(f"Color palette: {series.color_palette.strip()}.")
    if not parts:
        parts.append(DEFAULT_STYLE)
    return "\n".join(parts)


def _entity_style(style_rules: str) -> str:
    return style_rules.strip()


class PromptCompiler:
    def __init__(self, constraints: list[str] | None = None):
        self.constraints = list(constraints or BASE_CONSTRAINTS)

    def studio_prompt(self, entity, series, instruction: str, *, editing: bool, reference_legend: str) -> str:
        identity = f"{entity.name}. {entity.description}"
        outfit = getattr(entity, "default_outfit", "")
        if outfit:
            identity += f"\nDefault outfit: {outfit}"
        return self._assemble(
            style="\n".join(filter(None, (_series_style(series), entity.style_rules))),
            identity=identity, locked=entity.locked_attributes or [],
            forbidden=entity.forbidden_changes or [], task=instruction.strip(),
            camera="Preserve source framing unless explicitly requested." if editing
            else "Follow the requested composition; leave safe framing margins.",
            reference_note=reference_legend or "No reference images were selected.",
            extra_constraints=[
                "Make only the requested change. Preserve all other source details."
                if editing else "Use the selected references for identities and recurring locations."
            ],
        )

    def _assemble(
        self,
        *,
        style: str,
        identity: str,
        locked: list[str],
        forbidden: list[str],
        task: str,
        camera: str,
        reference_note: str,
        extra_constraints: list[str] | None = None,
    ) -> str:
        sections = [
            f"STYLE:\n{style}",
            f"IDENTITY:\n{identity}",
            f"LOCKED ATTRIBUTES:\n{_bullets(locked)}",
            f"FORBIDDEN CHANGES:\n{_bullets(forbidden)}",
            f"TASK:\n{task}",
            f"CAMERA / COMPOSITION:\n{camera}",
            f"REFERENCES:\n{reference_note}",
            "CONSTRAINTS:\n" + _bullets(self.constraints + list(extra_constraints or [])),
        ]
        return "\n\n".join(sections)

    def character_master_prompt(
        self, character: Character, series: Series | None, idea: str = "", has_references: bool = False
    ) -> str:
        style = "\n".join(
            part
            for part in (
                _series_style(series),
                _entity_style(character.style_rules),
            )
            if part
        )
        identity = (
            f"{character.name}. {character.description.strip() or 'Cartoon character.'}\n"
            f"Default outfit: {character.default_outfit.strip() or 'as described above'}."
        )
        task = CHARACTER_ROLE_INSTRUCTIONS["master"]
        if idea.strip():
            task += f"\nAdditional art direction from the user: {idea.strip()}"
        if has_references:
            task += (
                "\nApproved references are attached. Refine the rendition without altering "
                "the character's identity, face, colors or outfit."
            )
        camera = (
            "Full character visible, centered, eye-level camera, clean neutral background, "
            "no other characters."
        )
        reference_note = (
            "Use the attached approved character images as the identity source of truth."
            if has_references
            else "No reference image yet; this is the initial master design proposal."
        )
        return self._assemble(
            style=style,
            identity=identity,
            locked=character.locked_attributes or [],
            forbidden=character.forbidden_changes or [],
            task=task,
            camera=camera,
            reference_note=reference_note,
        )

    def character_variant_prompt(
        self,
        character: Character,
        series: Series | None,
        role: str,
        has_master: bool = True,
    ) -> str:
        style = "\n".join(
            part
            for part in (
                _series_style(series),
                _entity_style(character.style_rules),
            )
            if part
        )
        identity = (
            f"{character.name}. {character.description.strip() or 'Cartoon character.'}\n"
            f"Default outfit: {character.default_outfit.strip() or 'as shown in the master reference'}."
        )
        instruction = CHARACTER_ROLE_INSTRUCTIONS.get(
            role, "Provide a new consistent view of this character."
        )
        task = (
            f"{instruction}\nChange only the requested view or expression. "
            "The character must remain unmistakably the same person."
        )
        camera = "Match the requested framing; keep the character fully inside the frame."
        reference_note = (
            "The first attached image is the approved master identity. Additional references "
            "show previously approved expressions, poses or angles of the same character."
            if has_master
            else "No approved master reference is available; generate carefully."
        )
        extra = [
            "Same face geometry, skin tone, hairstyle, eyebrows and body proportions.",
            "Same outfit colors and accessories as the master reference.",
        ]
        return self._assemble(
            style=style,
            identity=identity,
            locked=character.locked_attributes or [],
            forbidden=character.forbidden_changes or [],
            task=task,
            camera=camera,
            reference_note=reference_note,
            extra_constraints=extra,
        )

    def location_master_prompt(
        self, location: Location, series: Series | None, idea: str = "", has_references: bool = False
    ) -> str:
        style = "\n".join(
            part
            for part in (
                _series_style(series),
                _entity_style(location.style_rules),
            )
            if part
        )
        type_label = LOCATION_TYPES.get(location.location_type, location.location_type)
        identity = (
            f"{location.name} ({type_label}).\n"
            f"{location.description.strip() or 'Recurring animated location.'}\n"
            f"{LOCATION_TYPE_HINTS.get(location.location_type, '')}"
        ).strip()
        task = LOCATION_ROLE_INSTRUCTIONS["master"]
        if idea.strip():
            task += f"\nAdditional art direction from the user: {idea.strip()}"
        if has_references:
            task += (
                "\nApproved references are attached. Keep the established design and stabilize "
                "the details that were previously approved."
            )
        camera = "Wide or three-quarter establishing composition, no characters, no text."
        reference_note = (
            "Use the attached approved location images as the design source of truth."
            if has_references
            else "No reference image yet; this is the initial master design proposal."
        )
        return self._assemble(
            style=style,
            identity=identity,
            locked=location.locked_attributes or [],
            forbidden=location.forbidden_changes or [],
            task=task,
            camera=camera,
            reference_note=reference_note,
        )

    def location_variant_prompt(
        self,
        location: Location,
        series: Series | None,
        role: str,
        has_master: bool = True,
    ) -> str:
        style = "\n".join(
            part
            for part in (
                _series_style(series),
                _entity_style(location.style_rules),
            )
            if part
        )
        type_label = LOCATION_TYPES.get(location.location_type, location.location_type)
        identity = (
            f"{location.name} ({type_label}).\n"
            f"{location.description.strip() or 'Recurring animated location.'}\n"
            f"{LOCATION_TYPE_HINTS.get(location.location_type, '')}"
        ).strip()
        instruction = LOCATION_ROLE_INSTRUCTIONS.get(
            role, "Provide a new consistent view of this location."
        )
        task = (
            f"{instruction}\nChange only the camera angle. The location design must stay "
            "identical to the approved references."
        )
        camera = "Keep perspective clean and readable; no people and no text."
        reference_note = (
            "The first attached image is the approved master view. Additional references "
            "show already approved angles of the same location."
            if has_master
            else "No approved master reference is available; generate carefully."
        )
        extra = [
            "Preserve wall colors, materials, furniture positions, windows and doors.",
            "Preserve vehicle body color, model, wheels and interior layout when applicable.",
        ]
        return self._assemble(
            style=style,
            identity=identity,
            locked=location.locked_attributes or [],
            forbidden=location.forbidden_changes or [],
            task=task,
            camera=camera,
            reference_note=reference_note,
            extra_constraints=extra,
        )

    def prop_master_prompt(
        self, prop: Prop, series: Series | None, idea: str = "", has_references: bool = False
    ) -> str:
        style = _series_style(series)
        identity = (
            f"{prop.name}. {prop.description.strip() or 'Recurring humorous prop.'}\n"
            f"Prop type: {prop.prop_type}."
        )
        task = PROP_ROLE_INSTRUCTIONS["master"]
        if idea.strip():
            task += f"\nAdditional art direction from the user: {idea.strip()}"
        camera = "Single object centered, clean neutral background, no characters."
        reference_note = (
            "Use the attached approved prop images as the design source of truth."
            if has_references
            else "No reference image yet; this is the initial master design proposal."
        )
        return self._assemble(
            style=style,
            identity=identity,
            locked=prop.locked_attributes or [],
            forbidden=prop.forbidden_changes or [],
            task=task,
            camera=camera,
            reference_note=reference_note,
        )

    def prop_variant_prompt(
        self,
        prop: Prop,
        series: Series | None,
        role: str,
        has_master: bool = True,
    ) -> str:
        style = _series_style(series)
        identity = (
            f"{prop.name}. {prop.description.strip() or 'Recurring humorous prop.'}\n"
            f"Prop type: {prop.prop_type}."
        )
        instruction = PROP_ROLE_INSTRUCTIONS.get(
            role, "Provide a new consistent view of this object."
        )
        reference_note = (
            "The first attached image is the approved master reference."
            if has_master
            else "No approved master reference is available; generate carefully."
        )
        return self._assemble(
            style=style,
            identity=identity,
            locked=prop.locked_attributes or [],
            forbidden=prop.forbidden_changes or [],
            task=instruction,
            camera="Neutral studio framing, no characters.",
            reference_note=reference_note,
            extra_constraints=["Same materials, colors and proportions as the reference."],
        )

    def consistency_prompt(self, entity_type: str, entity_name: str) -> str:
        return (
            f"Compare the FIRST image (new candidate) with the remaining approved reference "
            f"images of the {entity_type} '{entity_name}'. Evaluate identity consistency, "
            "colors, outfit/props, layout, character count, camera framing and visible "
            "deformations. The scores are advisory and must not auto-approve assets without "
            "human confirmation. Return JSON only."
        )


CONSISTENCY_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["approved", "needs_review", "rejected"],
        },
        "overall_score": {"type": "number"},
        "checks": {
            "type": "object",
            "properties": {
                "character_identity": {"type": "number"},
                "outfit": {"type": "number"},
                "location_identity": {"type": "number"},
                "colors": {"type": "number"},
                "props_and_layout": {"type": "number"},
                "composition": {"type": "number"},
                "deformations": {"type": "number"},
            },
            "required": [
                "character_identity",
                "colors",
                "props_and_layout",
                "composition",
            ],
        },
        "issues": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "extra_characters": {"type": "array", "items": {"type": "string"}},
        "missing_characters": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "overall_score", "checks", "issues", "summary"],
}
