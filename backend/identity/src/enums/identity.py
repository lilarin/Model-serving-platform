from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    CLIENT = "client"
    WORKER = "worker"
