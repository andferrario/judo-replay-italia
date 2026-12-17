"""Checking contest start times against the video (see design/video-check.md).

The logic (names, search, decide) is pure and works on text read from the video. Where the
pictures come from and how they are read sits behind the ports in ``ports.py``; the YouTube and
Apple Vision adapters are imported only by the command that runs a real check.
"""
