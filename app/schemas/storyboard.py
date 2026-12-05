"""Structured storyboard schemas for the AI Director milestone.

The LLM must return data validated by these models instead of free-form text.
Field names follow the production plan (Episode > Scene > Shot > Dialogue).
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

CAMERA_PRESETS = (
    "wide",
    "medium",
    "close_up",
    "extreme_close_up",
    "over_shoulder",
    "driver_closeup",
    "front_windshield",
    "passenger_view",
    "rear_view",
    "low_angle",
    "high_angle",
)


class DialogueLine(BaseModel):
    character_id: str = ""
    character_name: str = ""
    text: str
    emotion: str = "neutral"
    pause_before_ms: int = 0


class ShotPlan(BaseModel):
    shot_id: str = ""
    camera_preset: str = "medium"
    duration_target_ms: int = 4000
    image_instruction: str = ""
    reference_ids: list[str] = Field(default_factory=list)
    reuse_asset_id: str | None = None
    dialogue: list[DialogueLine] = Field(default_factory=list)
    notes: str = ""

    @field_validator("duration_target_ms")
    @classmethod
    def _positive_duration(cls, value: int) -> int:
        return max(500, min(value, 60_000))


class ScenePlan(BaseModel):
    scene_id: str = ""
    title: str = ""
    location_id: str | None = None
    characters: list[str] = Field(default_factory=list)
    summary: str = ""
    shots: list[ShotPlan] = Field(default_factory=list)


class EpisodePlan(BaseModel):
    title: str
    language: str = "el"
    logline: str = ""
    style_id: str | None = None
    scenes: list[ScenePlan] = Field(default_factory=list)
    notes: str = ""

    def shot_count(self) -> int:
        return sum(len(scene.shots) for scene in self.scenes)

    def duration_ms(self) -> int:
        return sum(
            shot.duration_target_ms
            for scene in self.scenes
            for shot in scene.shots
        )


EPISODE_PLAN_SCHEMA = EpisodePlan.model_json_schema()
