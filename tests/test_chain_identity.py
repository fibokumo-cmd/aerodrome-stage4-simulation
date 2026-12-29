import pytest

from src.chain_identity import (
    BlockRef,
    ChainObservationBatch,
    ChainRef,
    MetricSpec,
    ObservationProvenance,
    PoolIdentity,
    PoolMetricObservation,
    TokenIdentity,
)

CHAIN = ChainRef("eip155", "8453")
TOKEN_A = TokenIdentity("0x" + "1" * 40, 6)
TOKEN_B = TokenIdentity("0x" + "2" * 40, 18)
POOL = PoolIdentity(
    chain=CHAIN,
    address="0x" + "3" * 40,
    protocol="aerodrome",
    factory_address="0x" + "4" * 40,
    token0=TOKEN_A,
    token1=TOKEN_B,
)
METRIC = MetricSpec("reserve0", "token_raw_units", 6)
PROVENANCE = ObservationProvenance("synthetic-fixture", "mock-adapter", "1.0", "fixture-001")


def make_batch(**overrides):
    values = dict(
        chain=CHAIN,
        block=BlockRef(100, "0x" + "a" * 64, "0x" + "b" * 64),
        observed_at=1_800_000_000,
        configuration_version="config-v1",
        provenance=PROVENANCE,
        observations=(PoolMetricObservation(POOL, METRIC, 123456),),
    )
    values.update(overrides)
    return ChainObservationBatch(**values)


def test_valid_batch_preserves_chain_block_and_raw_value():
    batch = make_batch()
    assert batch.chain == CHAIN
    assert batch.block.number == 100
    assert batch.observations[0].value_raw == 123456
    assert batch.schema_version == 1


def test_evm_addresses_are_normalized_for_identity():
    token = TokenIdentity("0x" + "A" * 40, 18)
    assert token.address == "0x" + "a" * 40


@pytest.mark.parametrize("value", ["0x1234", "not-an-address", "", None])
def test_invalid_evm_address_rejected(value):
    with pytest.raises(ValueError):
        TokenIdentity(value, 18)


@pytest.mark.parametrize("value", [True, -1, 1.5, "10"])
def test_invalid_raw_metric_value_rejected(value):
    with pytest.raises(ValueError):
        PoolMetricObservation(POOL, METRIC, value)


@pytest.mark.parametrize("value", [True, -1, 256, 1.5])
def test_invalid_token_decimals_rejected(value):
    with pytest.raises(ValueError):
        TokenIdentity("0x" + "5" * 40, value)


def test_mismatched_chain_rejected():
    other_chain = ChainRef("eip155", "1")
    other_pool = PoolIdentity(
        other_chain, "0x" + "6" * 40, "aerodrome",
        "0x" + "7" * 40, TOKEN_A, TOKEN_B
    )
    with pytest.raises(ValueError, match="batch chain"):
        make_batch(observations=(PoolMetricObservation(other_pool, METRIC, 1),))


def test_duplicate_pool_metric_rejected():
    item = PoolMetricObservation(POOL, METRIC, 1)
    with pytest.raises(ValueError, match="duplicate"):
        make_batch(observations=(item, item))


def test_same_token_cannot_occupy_both_pool_sides():
    with pytest.raises(ValueError, match="distinct"):
        PoolIdentity(CHAIN, "0x" + "8" * 40, "aerodrome",
                     "0x" + "9" * 40, TOKEN_A, TOKEN_A)


def test_malformed_block_hash_rejected():
    with pytest.raises(ValueError, match="32-byte"):
        BlockRef(1, "0x1234", "0x" + "b" * 64)


def test_empty_observation_batch_rejected():
    with pytest.raises(ValueError, match="non-empty tuple"):
        make_batch(observations=())


def test_boolean_timestamp_rejected():
    with pytest.raises(ValueError, match="Unix seconds"):
        make_batch(observed_at=True)


def test_unsupported_schema_version_rejected():
    with pytest.raises(ValueError, match="unsupported"):
        make_batch(schema_version=2)
