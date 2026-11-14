from enum import StrEnum


class CredentialRole(StrEnum):
    ADMIN = "admin"
    CLIENT = "client"
    WORKER = "worker"


class CredentialRejectionReason(StrEnum):
    INVALID = "invalid"
    EXPIRED = "expired"
    REVOKED = "revoked"
