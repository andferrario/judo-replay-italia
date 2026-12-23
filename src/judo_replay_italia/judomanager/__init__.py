"""Tournaments from the JudoManager portal: ``client`` asks for them, ``mapper`` translates the answers,
``source`` puts the two together for the rest of the program."""

from .source import JudoManager

__all__ = ["JudoManager"]
