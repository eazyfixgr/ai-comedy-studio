"""UI-independent error reports, including chained tracebacks without locals."""

from __future__ import annotations

import platform
import sys
import threading
import traceback
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from types import TracebackType

from app import __version__
from app.core.redaction import redact, sanitize_data


@dataclass(frozen=True)
class ErrorReport:
    title: str
    message: str
    traceback_text: str = ""
    exception_type: str = ""
    context: dict = field(default_factory=dict)
    report_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12].upper())
    occurred_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    app_version: str = __version__
    python_version: str = platform.python_version()
    platform_name: str = platform.platform()

    @classmethod
    def capture(
        cls, title: str, message: str = "", *, exception: BaseException | None = None,
        details: str = "", context: dict | None = None, tb: TracebackType | None = None,
    ) -> ErrorReport:
        info = dict(context or {})
        info.setdefault("thread", threading.current_thread().name)
        trace = ""
        if exception is not None:
            trace = "".join(traceback.format_exception(
                type(exception), exception, tb or exception.__traceback__
            ))
            for name in ("provider", "status_code", "retryable", "request_id"):
                value = getattr(exception, name, None)
                if value is not None:
                    info.setdefault(name, value)
            technical = getattr(exception, "technical_details", "")
            if technical:
                trace += f"\nProvider diagnostics:\n{technical}"
        if details:
            trace = f"{trace}\n{details}".strip()
        return cls(
            title=redact(title), message=redact(message or str(exception or title)),
            traceback_text=redact(trace),
            exception_type=type(exception).__name__ if exception is not None else "",
            context=sanitize_data(info),
        )

    def to_dict(self) -> dict:
        return sanitize_data(asdict(self))

    @classmethod
    def from_dict(cls, data: dict) -> ErrorReport:
        fields = cls.__dataclass_fields__
        return cls(**{key: value for key, value in sanitize_data(data).items() if key in fields})

    def as_text(self) -> str:
        context = "\n".join(f"  {key}: {value}" for key, value in self.context.items())
        return redact(
            f"AI Comedy Studio — Αναφορά σφάλματος {self.report_id}\n"
            f"UTC: {self.occurred_at}\nΈκδοση: {self.app_version}\n"
            f"Python: {self.python_version}\nΣύστημα: {self.platform_name}\n"
            f"Ενέργεια: {self.title}\nΤύπος: {self.exception_type or 'Application error'}\n"
            f"\nΜήνυμα:\n{self.message}\n\nΠεριβάλλον ενέργειας:\n{context or '  —'}\n"
            f"\nΤεχνικές λεπτομέρειες:\n{self.traceback_text or self.message}\n"
        )


def current_report(title: str, message: str, **kwargs) -> ErrorReport:
    exception = kwargs.pop("exception", None) or sys.exception()
    return ErrorReport.capture(title, message, exception=exception, **kwargs)
