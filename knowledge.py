"""Reviewed FAQ entries shared by the prompts, local answers and citations."""
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, HttpUrl, PositiveInt, model_validator


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1, str_strip_whitespace=True)


class Source(Policy):
    id: PositiveInt
    section: str
    text: str
    url: HttpUrl
    checked: date

    @model_validator(mode="after")
    def check_link(self):
        publishers = {"www.vips.edu", "www.engineering.vips.edu", "learn.engineering.vips.edu", "ipu.ac.in", "www.ipu.ac.in"}
        if self.url.scheme != "https" or self.url.host not in publishers:
            raise ValueError("Expected an official VIPS or GGSIPU HTTPS link")
        return self


class VerifiedEntry(Source):
    question: str


class Knowledge(Policy):
    institute: str
    verified: list[VerifiedEntry]

    @model_validator(mode="after")
    def check_entries(self):
        ids = {s.id for s in self.verified}
        questions = {" ".join(s.question.casefold().split()).rstrip("?!.") for s in self.verified}
        if len(ids) != len(self.verified) or len(questions) != len(self.verified):
            raise ValueError("Duplicate FAQ ID or question")
        if not set(range(1, 12)) <= ids:
            raise ValueError("Missing core policy entry")
        return self

    def sources(self) -> list[Source]:
        return [Source(**s.model_dump(exclude={"question"})) for s in self.verified]

    def render(self) -> str:
        lines = [f"{self.institute} — FAQ Knowledge Base:"]
        previous = None
        for source in self.verified:
            if source.section != previous:
                lines.extend(["", source.section + ":"])
                previous = source.section
            lines.append(f"{source.id}. {source.text}")
        return "\n".join(lines)


KB = Knowledge.model_validate_json(Path(__file__).with_name("knowledge_base.json").read_bytes())
