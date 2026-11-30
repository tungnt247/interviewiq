from app.core.errors import Unprocessable
from app.domains.base import DomainPack
from app.domains.comtor import COMTOR_PACK
from app.domains.it import IT_PACK

_REGISTRY: dict[str, DomainPack] = {}


def register(pack: DomainPack) -> None:
    _REGISTRY[pack.key] = pack


def get_domain(key: str) -> DomainPack:
    try:
        return _REGISTRY[key]
    except KeyError as exc:
        raise Unprocessable(f"Unknown domain '{key}'. Available: {', '.join(_REGISTRY)}") from exc


def all_domains() -> list[DomainPack]:
    return list(_REGISTRY.values())


register(IT_PACK)
register(COMTOR_PACK)
