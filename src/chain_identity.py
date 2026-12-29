"""Provider-neutral chain identity and observation schema (Stage 5M).

This module defines validated, immutable data contracts for synthetic chain
observations. It performs no RPC, provider, wallet, or network operations.
Address validation checks EVM syntax only; it does not prove deployment,
ownership, checksum validity, or on-chain relationships.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

SCHEMA_VERSION = 1
_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
_HASH_RE = re.compile(r"^0x[0-9a-fA-F]{64}$")
_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


def _non_empty(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _identifier(value: object, field: str) -> str:
    result = _non_empty(value, field)
    if not _IDENTIFIER_RE.fullmatch(result):
        raise ValueError(f"{field} contains unsupported characters or is too long")
    return result


def _non_negative_int(value: object, field: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _evm_address(value: object, field: str) -> str:
    result = _non_empty(value, field)
    if not _ADDRESS_RE.fullmatch(result):
        raise ValueError(f"{field} must be a 20-byte EVM address")
    return result.lower()


def _hash32(value: object, field: str) -> str:
    result = _non_empty(value, field)
    if not _HASH_RE.fullmatch(result):
        raise ValueError(f"{field} must be a 32-byte hex hash")
    return result.lower()


@dataclass(frozen=True)
class ChainRef:
    """Chain namespace and reference; e.g. namespace='eip155', reference='8453'."""
    namespace: str
    reference: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "namespace", _identifier(self.namespace, "namespace"))
        object.__setattr__(self, "reference", _identifier(self.reference, "reference"))


@dataclass(frozen=True)
class BlockRef:
    number: int
    block_hash: str
    parent_hash: str

    def __post_init__(self) -> None:
        _non_negative_int(self.number, "block number")
        object.__setattr__(self, "block_hash", _hash32(self.block_hash, "block_hash"))
        object.__setattr__(self, "parent_hash", _hash32(self.parent_hash, "parent_hash"))


@dataclass(frozen=True)
class TokenIdentity:
    address: str
    decimals: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "address", _evm_address(self.address, "token address"))
        if type(self.decimals) is not int or not 0 <= self.decimals <= 255:
            raise ValueError("token decimals must be an integer from 0 to 255")


@dataclass(frozen=True)
class PoolIdentity:
    chain: ChainRef
    address: str
    protocol: str
    factory_address: str
    token0: TokenIdentity
    token1: TokenIdentity

    def __post_init__(self) -> None:
        if not isinstance(self.chain, ChainRef):
            raise ValueError("pool chain must be a ChainRef")
        object.__setattr__(self, "address", _evm_address(self.address, "pool address"))
        object.__setattr__(self, "factory_address", _evm_address(self.factory_address, "factory address"))
        object.__setattr__(self, "protocol", _identifier(self.protocol, "protocol"))
        if not isinstance(self.token0, TokenIdentity) or not isinstance(self.token1, TokenIdentity):
            raise ValueError("token0 and token1 must be TokenIdentity values")
        if self.token0.address == self.token1.address:
            raise ValueError("pool token addresses must be distinct")


@dataclass(frozen=True)
class MetricSpec:
    """Meaning and raw-unit scale of one observed scalar; not an inferred TVL."""
    metric_id: str
    unit: str
    decimals: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "metric_id", _identifier(self.metric_id, "metric_id"))
        object.__setattr__(self, "unit", _identifier(self.unit, "metric unit"))
        if type(self.decimals) is not int or not 0 <= self.decimals <= 255:
            raise ValueError("metric decimals must be an integer from 0 to 255")


@dataclass(frozen=True)
class ObservationProvenance:
    source_id: str
    adapter_name: str
    adapter_version: str
    fixture_id: str

    def __post_init__(self) -> None:
        for field in ("source_id", "adapter_name", "adapter_version", "fixture_id"):
            object.__setattr__(self, field, _identifier(getattr(self, field), field))


@dataclass(frozen=True)
class PoolMetricObservation:
    pool: PoolIdentity
    metric: MetricSpec
    value_raw: int

    def __post_init__(self) -> None:
        if not isinstance(self.pool, PoolIdentity):
            raise ValueError("pool must be a PoolIdentity")
        if not isinstance(self.metric, MetricSpec):
            raise ValueError("metric must be a MetricSpec")
        _non_negative_int(self.value_raw, "value_raw")


@dataclass(frozen=True)
class ChainObservationBatch:
    chain: ChainRef
    block: BlockRef
    observed_at: int
    configuration_version: str
    provenance: ObservationProvenance
    observations: tuple[PoolMetricObservation, ...]
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not isinstance(self.chain, ChainRef):
            raise ValueError("chain must be a ChainRef")
        if not isinstance(self.block, BlockRef):
            raise ValueError("block must be a BlockRef")
        _non_negative_int(self.observed_at, "observed_at Unix seconds")
        object.__setattr__(self, "configuration_version", _identifier(self.configuration_version, "configuration_version"))
        if not isinstance(self.provenance, ObservationProvenance):
            raise ValueError("provenance must be an ObservationProvenance")
        if type(self.schema_version) is not int or self.schema_version != SCHEMA_VERSION:
            raise ValueError(f"unsupported observation schema version: {self.schema_version!r}")
        if not isinstance(self.observations, tuple) or not self.observations:
            raise ValueError("observations must be a non-empty tuple")
        seen: set[tuple[str, str, str]] = set()
        for item in self.observations:
            if not isinstance(item, PoolMetricObservation):
                raise ValueError("each observation must be a PoolMetricObservation")
            if item.pool.chain != self.chain:
                raise ValueError("all pool identities must match the batch chain")
            key = (item.pool.address, item.metric.metric_id, item.metric.unit)
            if key in seen:
                raise ValueError("duplicate pool and metric observation")
            seen.add(key)
