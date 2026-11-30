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
        """`dayNN.gb line N: message`, then up to 3 suggestions:

        one:    `... I don't understand "Put x in q." Did you mean: "Put X into NAME."?`
        several: `... Did you mean:` followed by one quoted suggestion per line.
        """
        text = f"{source_name} line {self.line}: {self.message}"
        shown = self.suggestions[:3]
        if not shown:
            return text
        if not text.endswith((".", "?", "!", '"')):
            text += "."
        if len(shown) == 1:
            return f'{text} Did you mean: "{shown[0]}"?'
        return f"{text} Did you mean:" + "".join(f'\n    "{s}"' for s in shown)
