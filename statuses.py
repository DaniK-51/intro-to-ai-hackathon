"""Outcome vocabulary shared by the simulator and the solver."""
from enum import StrEnum


class Status(StrEnum):
    OK = "ok"
    ERROR = "error"
    INCOMPLETE = "incomplete"
