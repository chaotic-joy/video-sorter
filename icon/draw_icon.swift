// Draws the More Sort app icon as a 1024x1024 PNG.
// Run: swift draw_icon.swift out.png   (make_icon.sh turns it into the .icns)
import AppKit

let size = 1024.0
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "icon.png"
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size), pixelsHigh: Int(size),
                           bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                           colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)

func hex(_ v: UInt32, _ a: CGFloat = 1) -> NSColor {
    NSColor(srgbRed: CGFloat(v >> 16 & 255) / 255, green: CGFloat(v >> 8 & 255) / 255,
            blue: CGFloat(v & 255) / 255, alpha: a)
}

// Background: macOS-style rounded square (824pt content area, centered) with a soft shadow.
let bg = NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 185, yRadius: 185)
NSGraphicsContext.saveGraphicsState()
let shadow = NSShadow()
shadow.shadowColor = hex(0x000000, 0.35); shadow.shadowBlurRadius = 24; shadow.shadowOffset = NSSize(width: 0, height: -10)
shadow.set()
hex(0x1B1E25).setFill(); bg.fill()
NSGraphicsContext.restoreGraphicsState()
NSGradient(starting: hex(0x323845), ending: hex(0x14161B))!.draw(in: bg, angle: -90)

// 3x3 grid of video tiles.
let area = 600.0, gap = 30.0, tile = (area - 2 * gap) / 3, origin = (size - area) / 2
func tileRect(_ col: Int, _ row: Int) -> NSRect {  // row 0 = top
    NSRect(x: origin + Double(col) * (tile + gap), y: origin + Double(2 - row) * (tile + gap), width: tile, height: tile)
}
for row in 0..<3 {
    for col in 0..<3 {
        let r = tileRect(col, row)
        let color: NSColor
        switch (col, row) {
        case (1, 1): color = hex(0x4C8DFF)       // playing
        case (2, 2): color = hex(0x34C759)       // kept
        case (0, 0): color = hex(0x3A404D, 0.45) // already reviewed (grayed out)
        default: color = hex(0x434A59)
        }
        color.setFill()
        NSBezierPath(roundedRect: r, xRadius: 30, yRadius: 30).fill()
    }
}

// Play triangle on the center tile.
let c = tileRect(1, 1)
let play = NSBezierPath()
let ph = tile * 0.42, cx = c.midX + ph * 0.1
play.move(to: NSPoint(x: cx - ph * 0.45, y: c.midY - ph / 2))
play.line(to: NSPoint(x: cx - ph * 0.45, y: c.midY + ph / 2))
play.line(to: NSPoint(x: cx + ph * 0.5, y: c.midY))
play.close()
play.lineJoinStyle = .round; play.lineWidth = 16
NSColor.white.setFill(); NSColor.white.setStroke()
play.fill(); play.stroke()

// Check mark on the kept tile.
let k = tileRect(2, 2)
let check = NSBezierPath()
check.move(to: NSPoint(x: k.minX + tile * 0.27, y: k.midY + tile * 0.01))
check.line(to: NSPoint(x: k.minX + tile * 0.43, y: k.midY - tile * 0.15))
check.line(to: NSPoint(x: k.minX + tile * 0.74, y: k.midY + tile * 0.18))
check.lineWidth = 26; check.lineCapStyle = .round; check.lineJoinStyle = .round
check.stroke()

NSGraphicsContext.current = nil
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: out))
print("wrote \(out)")
