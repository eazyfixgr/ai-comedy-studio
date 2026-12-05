"""Keep the user's small-module requirement enforced as the application grows."""

from pathlib import Path


def test_handwritten_application_modules_stay_below_700_lines():
    source = Path(__file__).resolve().parents[1] / "app"
    oversized = []
    for path in source.rglob("*.py"):
        lines = len(path.read_text(encoding="utf-8").splitlines())
        if lines > 700:
            oversized.append(f"{path.relative_to(source)}: {lines}")
    assert not oversized, "Split modules by responsibility before adding more code:\n" + "\n".join(oversized)
