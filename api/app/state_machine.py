from enum import StrEnum


class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    RESOLVED = "resolved"
    CLOSED = "closed"

TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.OPEN: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.IN_PROGRESS: {TicketStatus.WAITING, TicketStatus.RESOLVED},
    TicketStatus.WAITING: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.RESOLVED: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.CLOSED: set()
}

class InvalidTransitionError(Exception):
    def __init__(self, current: TicketStatus, target: TicketStatus) -> None: 
        self.current = current
        self.target = target
        super().__init__(f"Cannot transition ticket from '{current}' to '{target}'. ")

def allowed_transitions(current: TicketStatus) -> list[TicketStatus]:
    return sorted(TRANSITIONS[current])

def assert_can_transition(current: TicketStatus, target: TicketStatus) -> None:
    if target not in TRANSITIONS[current]:
        raise InvalidTransitionError(current, target)