"""Reading text with Apple Vision (macOS), through pyobjc: no Xcode needed.

Vision aborts the process on some ordinary pictures, the same ones every time; the same picture
a couple of pixels smaller reads fine. Run it behind ``IsolatedReader`` with ``shrink`` as retouch.
"""
from __future__ import annotations

import Quartz
import Vision
from Foundation import NSData, NSMutableData

from .ports import TextLine

ACCURATE = 0  # VNRequestTextRecognitionLevelAccurate: the fast level misreads clocks and codes


class VisionReader:
    def read(self, image: bytes) -> list[TextLine]:
        source = Quartz.CGImageSourceCreateWithData(NSData.dataWithBytes_length_(image, len(image)), None)
        picture = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(ACCURATE)
        request.setUsesLanguageCorrection_(False)  # names are not dictionary words
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(picture, None)
        ok, error = handler.performRequests_error_([request], None)
        if not ok:
            raise RuntimeError(f"Apple Vision could not read the image: {error}")
        out = []
        for result in request.results() or []:
            box = result.boundingBox()  # fractions, from the bottom left corner
            out.append(TextLine(result.topCandidates_(1)[0].string(), box.origin.x,
                                1 - box.origin.y - box.size.height, box.size.width, box.size.height))
        return out


def shrink(image: bytes, pixels: int = 2) -> bytes:
    """The same picture, ``pixels`` narrower and shorter, as PNG."""
    source = Quartz.CGImageSourceCreateWithData(NSData.dataWithBytes_length_(image, len(image)), None)
    picture = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
    width = Quartz.CGImageGetWidth(picture) - pixels
    height = Quartz.CGImageGetHeight(picture) - pixels
    context = Quartz.CGBitmapContextCreate(None, width, height, 8, 0, Quartz.CGColorSpaceCreateDeviceRGB(),
                                           Quartz.kCGImageAlphaPremultipliedLast)
    Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, width, height), picture)
    out = NSMutableData.data()
    destination = Quartz.CGImageDestinationCreateWithData(out, "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(destination, Quartz.CGBitmapContextCreateImage(context), None)
    Quartz.CGImageDestinationFinalize(destination)
    return bytes(out)
