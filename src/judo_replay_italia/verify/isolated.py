"""A text reader run in its own process, so that a crash inside it costs at most one picture.

Apple Vision aborts the whole process on some ordinary frames (a memory error inside its text
detector, the same frame every time). Behind this wrapper a fresh process reads that picture again,
retouched so as not to hit the same fault; if that fails too, the picture is Unreadable.
"""
from __future__ import annotations

import multiprocessing
from collections.abc import Callable
from multiprocessing.connection import Connection

from .ports import TextLine, TextReader, Unreadable


class IsolatedReader:
    def __init__(self, make_reader: Callable[[], TextReader], retouch: Callable[[bytes], bytes] | None = None):
        """``make_reader`` builds the real reader inside the worker process; it must be picklable,
        as a class defined at module level is. ``retouch`` alters a picture the reader crashed on,
        for one more try."""
        self._make_reader = make_reader
        self._retouch = retouch
        self._context = multiprocessing.get_context("spawn")  # a clean process: no inherited Objective-C state
        self._worker: multiprocessing.process.BaseProcess | None = None
        self._pipe: Connection | None = None
        self.retouched = 0  # pictures read only on the second try
        self.unread = 0  # pictures lost to a crash of the reader

    def read(self, image: bytes) -> list[TextLine]:
        lines = self._try(image)
        if lines is None and self._retouch is not None:
            lines = self._try(self._retouch(image))
            self.retouched += lines is not None
        if lines is None:
            self.unread += 1
            raise Unreadable("the text reader crashed on this picture, retouched or not")
        return lines

    def _try(self, image: bytes) -> list[TextLine] | None:
        """The lines read, or None if the worker died on the picture."""
        if self._worker is None or not self._worker.is_alive():
            self._start()
        try:
            self._pipe.send_bytes(image)
            ok, answer = self._pipe.recv()
        except (EOFError, OSError):
            self._stop()
            return None
        if not ok:
            raise answer
        return answer

    def close(self) -> None:
        self._stop()

    def _start(self) -> None:
        self._pipe, theirs = self._context.Pipe()
        self._worker = self._context.Process(target=_serve, args=(self._make_reader, theirs), daemon=True)
        self._worker.start()
        theirs.close()
        try:
            self._pipe.recv()  # ready: the reader is built
        except EOFError:
            self._stop()
            raise RuntimeError("the text reader's process could not start") from None

    def _stop(self) -> None:
        if self._worker is not None:
            self._pipe.close()
            self._worker.kill()
            self._worker.join()
            self._worker = self._pipe = None


def _serve(make_reader: Callable[[], TextReader], pipe: Connection) -> None:
    reader = make_reader()
    pipe.send("ready")
    while True:
        try:
            image = pipe.recv_bytes()
        except EOFError:
            return
        try:
            pipe.send((True, reader.read(image)))
        except Exception as error:  # an ordinary failure goes back to the caller
            pipe.send((False, error))
