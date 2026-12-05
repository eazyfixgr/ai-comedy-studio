from __future__ import annotations

from app.ai.prompt_compiler import CONSISTENCY_SCHEMA, PromptCompiler


def test_character_master_prompt_contains_identity_and_constraints(studio, series, character):
    compiler = PromptCompiler()
    prompt = compiler.character_master_prompt(character, series, idea="neutral studio")
    assert "Bob" in prompt
    assert "orange shirt" in prompt
    assert "bald head" in prompt
    assert "no glasses" in prompt
    assert "No text" in prompt
    assert "neutral studio" in prompt
    assert "STYLE:" in prompt


def test_variant_prompt_uses_role_and_master_reference(character, series):
    compiler = PromptCompiler()
    prompt = compiler.character_variant_prompt(
        character, series, "expression:anger", has_master=True
    )
    assert "angry" in prompt
    assert "approved master" in prompt
    assert "same person" in prompt.lower() or "same character" in prompt.lower()


def test_location_prompt_has_car_identity_rules(studio, series):
    location = studio.repos.locations.create(
        name="Blue car",
        series_id=series.id,
        description="Old blue family car.",
        location_type="car",
        locked_attributes=["blue body", "steering wheel on the left"],
    )
    compiler = PromptCompiler()
    prompt = compiler.location_master_prompt(location, series)
    assert "Blue car" in prompt
    assert "body color" in prompt
    assert "blue body" in prompt
    assert "interior layout" in prompt


def test_consistency_schema_has_required_fields():
    assert CONSISTENCY_SCHEMA["required"] == [
        "verdict",
        "overall_score",
        "checks",
        "issues",
        "summary",
    ]
    assert "character_identity" in CONSISTENCY_SCHEMA["properties"]["checks"]["properties"]
