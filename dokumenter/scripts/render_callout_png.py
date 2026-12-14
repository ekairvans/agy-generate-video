#!/usr/bin/env python3
"""Render transparent 1920x1080 PNG typography callouts or crimson quote banners using macOS AppKit."""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

SWIFT_RENDERER = r'''
import AppKit
import Foundation

let args = CommandLine.arguments
guard args.count >= 4 else { exit(1) }
let mode = args[1] // "title" or "banner"
let text = args[2]
let outPath = args[3]

let width: CGFloat = 1920
let height: CGFloat = 1080
let rep = NSBitmapImageRep(
    bitmapDataPlanes: nil,
    pixelsWide: Int(width),
    pixelsHigh: Int(height),
    bitsPerSample: 8,
    samplesPerPixel: 4,
    hasAlpha: true,
    isPlanar: false,
    colorSpaceName: .deviceRGB,
    bytesPerRow: 0,
    bitsPerPixel: 0
)!
NSGraphicsContext.saveGraphicsState()
let ctx = NSGraphicsContext(bitmapImageRep: rep)!
NSGraphicsContext.current = ctx
NSColor.clear.set()
NSRect(x: 0, y: 0, width: width, height: height).fill()

let paragraph = NSMutableParagraphStyle()
paragraph.alignment = .center
paragraph.lineBreakMode = .byWordWrapping

let shadow = NSShadow()
shadow.shadowColor = NSColor(white: 0.0, alpha: 0.85)
shadow.shadowOffset = NSSize(width: 0, height: -4)
shadow.shadowBlurRadius = 12

if mode == "banner" {
    let font = NSFont.systemFont(ofSize: 42, weight: .bold)
    let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: NSColor.white,
        .paragraphStyle: paragraph,
        .shadow: shadow
    ]
    let maxW: CGFloat = 1400
    let rect = (text as NSString).boundingRect(
        with: NSSize(width: maxW, height: 400),
        options: [.usesLineFragmentOrigin, .usesFontLeading],
        attributes: attrs
    )
    let padX: CGFloat = 44
    let padY: CGFloat = 22
    let boxW = min(maxW + padX * 2, rect.width + padX * 2)
    let boxH = rect.height + padY * 2
    let boxRect = NSRect(x: (width - boxW) / 2, y: (height - boxH) / 2, width: boxW, height: boxH)
    NSColor(calibratedRed: 0.43, green: 0.05, blue: 0.05, alpha: 0.86).setFill()
    NSBezierPath(roundedRect: boxRect, xRadius: 8, yRadius: 8).fill()
    let textRect = NSRect(x: (width - maxW) / 2, y: (height - rect.height) / 2, width: maxW, height: rect.height)
    (text as NSString).draw(in: textRect, withAttributes: attrs)
} else {
    let font = NSFont(name: "Georgia-Bold", size: 112) ?? NSFont.systemFont(ofSize: 112, weight: .heavy)
    let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: NSColor.white,
        .paragraphStyle: paragraph,
        .shadow: shadow,
        .kern: 4.0
    ]
    let maxW: CGFloat = 1560
    let rect = (text as NSString).boundingRect(
        with: NSSize(width: maxW, height: 500),
        options: [.usesLineFragmentOrigin, .usesFontLeading],
        attributes: attrs
    )
    let textRect = NSRect(x: (width - maxW) / 2, y: (height - rect.height) / 2, width: maxW, height: rect.height)
    (text as NSString).draw(in: textRect, withAttributes: attrs)
}

NSGraphicsContext.restoreGraphicsState()
if let png = rep.representation(using: .png, properties: [:]) {
    try png.write(to: URL(fileURLWithPath: outPath))
} else {
    exit(2)
}
'''


def render_callout(text: str, out_png: Path, mode: str = "title") -> bool:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False, encoding="utf-8") as tf:
        tf.write(SWIFT_RENDERER)
        swift_path = Path(tf.name)
    try:
        proc = subprocess.run(
            ["swift", str(swift_path), mode, text, str(out_png.resolve())],
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode == 0 and out_png.exists()
    finally:
        swift_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render transparent 1920x1080 callout PNG")
    parser.add_argument("--text", required=True, help="Callout text")
    parser.add_argument("--output", required=True, help="Output PNG path")
    parser.add_argument("--mode", default="title", choices=("title", "banner"), help="Overlay style")
    args = parser.parse_args()
    ok = render_callout(args.text, Path(args.output), mode=args.mode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
