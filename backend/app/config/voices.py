from dataclasses import dataclass

from app.services import config_loader


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    gender: str
    locale: str
    edge_voice: str
    color: str
    preview_text: str = ""


def _to_voice(data: dict) -> Voice:
    return Voice(
        id=data["id"],
        name=data["name"],
        gender=data["gender"],
        locale=data["locale"],
        edge_voice=data["edge_voice"],
        color=data["color"],
        preview_text=data.get("preview_text", ""),
    )


def get_voices() -> list[Voice]:
    return [_to_voice(v) for v in config_loader.get_voices()]


def get_voice_by_id(voice_id: str) -> Voice | None:
    data = config_loader.get_voice_by_id(voice_id)
    return _to_voice(data) if data else None


# Compatibility for existing imports
class _VoiceProxy:
    def get(self, key: str, default: Voice | None = None) -> Voice | None:
        v = get_voice_by_id(key)
        return v if v else default

    def __getitem__(self, key: str) -> Voice:
        v = self.get(key)
        if not v:
            raise KeyError(key)
        return v

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and get_voice_by_id(key) is not None


VOICE_BY_ID = _VoiceProxy()
