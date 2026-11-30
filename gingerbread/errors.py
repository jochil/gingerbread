"""Errors reported to the user with the .gb line number."""

from dataclasses import dataclass, field


@dataclass
class GingerbreadError(Exception):
    """A problem in a .gb file, reported as `dayNN.gb line N: message`."""

    line: int
    message: str
    column: int | None = None
    suggestions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def __str__(self) -> str:
        return f"line {self.line}: {self.message}"

    def format(self, source_name: str) -> str:
        text = f"{source_name} line {self.line}: {self.message}"
        if self.suggestions:
            text += "\nDid you mean: " + " / ".join(self.suggestions)
        return text
