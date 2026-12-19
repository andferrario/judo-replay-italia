"""Timing every contest from the video (see design/video-check.md).

``read`` reads the scoreboard on screen (Apple Vision behind the ``TextReader`` port, in its own
process), ``match`` finds and times each contest, ``review`` serves the page to check the doubtful ones.
"""
