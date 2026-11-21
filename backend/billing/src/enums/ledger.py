from enum import StrEnum


class LedgerKind(StrEnum):
    CREDIT = "credit"
    RESERVATION = "reservation"
    RELEASE = "release"
    SETTLEMENT = "settlement"
