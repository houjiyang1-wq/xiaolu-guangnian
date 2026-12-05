from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Memory:
    id: str
    occurred_at: str
    created_at: str
    source: str
    title: str
    transcript: str
    summary: str
    people: list[str]
    places: list[str]
    tags: list[str]
    importance: float
    visibility: str
    client_event_id: str | None

    def as_dict(self) -> dict:
        return asdict(self)
