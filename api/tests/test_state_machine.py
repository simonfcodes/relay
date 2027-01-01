import pytest

from app.state_machine import (
    InvalidTransitionError,
    TicketStatus,
    allowed_transitions,
    assert_can_transition,
)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TicketStatus.OPEN, TicketStatus.IN_PROGRESS),
        (TicketStatus.OPEN, TicketStatus.CLOSED),
        (TicketStatus.IN_PROGRESS, TicketStatus.WAITING),
        (TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED),
        (TicketStatus.WAITING, TicketStatus.IN_PROGRESS),
        (TicketStatus.RESOLVED, TicketStatus.CLOSED)
    ],
)
def test_valid_transitions_succeed(current: TicketStatus, target: TicketStatus) -> None:
    assert_can_transition(current, target)

@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TicketStatus.OPEN, TicketStatus.RESOLVED),
        (TicketStatus.OPEN, TicketStatus.WAITING),
        (TicketStatus.CLOSED, TicketStatus.OPEN),
        (TicketStatus.CLOSED, TicketStatus.IN_PROGRESS)
    ]
)
def test_invalid_transitions_raise(current: TicketStatus, target: TicketStatus) -> None:
    with pytest.raises(InvalidTransitionError):
        assert_can_transition(current, target)

def test_closed_has_no_allowed_transitions() -> None:
    assert allowed_transitions(TicketStatus.CLOSED) == []