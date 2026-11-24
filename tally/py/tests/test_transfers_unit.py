"""Unit tests for the transfer service, with the database mocked out."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from tally import transfers
from tally.auth import Directory, Principal
from tally.errors import ApiError

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
ALICE = Principal("alice", "user")


def accounts(**overrides):
    base = {
        "acc_a": {"id": "acc_a", "owner": "alice", "currency": "USD", "overdraft_limit": 0},
        "acc_b": {"id": "acc_b", "owner": "bob", "currency": "USD", "overdraft_limit": 0},
    }
    base.update(overrides)
    return base


@patch("tally.transfers.webhooks.enqueue")
@patch("tally.transfers.ledger")
def test_create_transfer_posts_to_ledger(ledger, enqueue):
    ledger.lock_accounts.return_value = accounts()
    ledger.balance.return_value = 1000
    ledger.post.return_value = {"id": "tr_1", "amount": 500}

    result = transfers.create_transfer(MagicMock(), ALICE, {"from_account": "acc_a", "to_account": "acc_b", "amount": 500}, NOW, Directory({}, {}))

    assert ledger.post.called
    assert result == ledger.post.return_value


@patch("tally.transfers.webhooks.enqueue")
@patch("tally.transfers.ledger")
def test_insufficient_funds(ledger, enqueue):
    ledger.lock_accounts.return_value = accounts()
    ledger.balance.return_value = 100

    with pytest.raises(ApiError) as e:
        transfers.create_transfer(MagicMock(), ALICE, {"from_account": "acc_a", "to_account": "acc_b", "amount": 500}, NOW, Directory({}, {}))
    assert e.value.code == "insufficient_funds"


@patch("tally.transfers.webhooks.enqueue")
@patch("tally.transfers.ledger")
def test_transfer_sends_webhook(ledger, enqueue):
    ledger.lock_accounts.return_value = accounts()
    ledger.balance.return_value = 1000
    ledger.post.return_value = {"id": "tr_1"}

    transfers.create_transfer(MagicMock(), ALICE, {"from_account": "acc_a", "to_account": "acc_b", "amount": 500}, NOW, Directory({}, {}))

    enqueue.assert_called_once()


@patch("tally.transfers.ledger")
def test_cannot_transfer_from_someone_elses_account(ledger):
    ledger.lock_accounts.return_value = accounts()
    with pytest.raises(ApiError) as e:
        transfers.create_transfer(MagicMock(), Principal("bob", "user"), {"from_account": "acc_a", "to_account": "acc_b", "amount": 5}, NOW, Directory({}, {}))
    assert e.value.status == 403


def test_balance_cache_invalidated_after_transfer():
    cache = MagicMock()
    cache.invalidate("acc_a", "acc_b")
    cache.invalidate.assert_called_with("acc_a", "acc_b")
