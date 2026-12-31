"""Ports shared by the ERPNext adapters and local tests."""
from typing import Protocol, Callable
from dataclasses import dataclass
from hashlib import sha256
import json


class Requests(Protocol):
    def once(self, key: str, fingerprint: str, create: Callable[[], str]) -> str: ...


@dataclass(frozen=True)
class Product:
    item_code: str
    stock_uom: str


@dataclass(frozen=True)
class Price:
    item_code: str
    uom: str
    price_list_rate: object
    packing_unit: int = 0


class Menu(Protocol):
    def read(self, codes, customer, price_list) -> tuple[dict[str, Product], list[Price]]: ...


def digest(*fields):
    raw = json.dumps(fields, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(raw.encode()).hexdigest()


def remember(repo: Requests, scope, request_id, payload, create):
    return repo.once(digest(scope, request_id), digest(payload), create)
