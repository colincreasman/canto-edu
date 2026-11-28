// Draws the app icon: the tone melody of do1 ze6 ("thank you", sol -> re) on a pitch staff.
//   swiftc -O ios/scripts/make_icon.swift -o /tmp/make_icon && /tmp/make_icon <out.png>
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let size = 1024
let space = CGColorSpace(name: CGColorSpace.sRGB)!
guard let context = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                              space: space, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { exit(1) }

func color(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) -> CGColor {
    CGColor(colorSpace: space, components: [r, g, b, a])!
}

// Background: deep teal to night blue.
let gradient = CGGradient(colorsSpace: space, colors: [color(0.05, 0.42, 0.45), color(0.06, 0.13, 0.27)] as CFArray,
                          locations: [0, 1])!
context.drawLinearGradient(gradient, start: CGPoint(x: 0, y: 1024), end: CGPoint(x: 1024, y: 0), options: [])

// Five staff lines: do re mi fa sol.
let levels: [Double] = [0, 2, 4, 5, 7]
func y(_ semitone: Double) -> CGFloat { CGFloat(300 + semitone * 62) }
context.setLineWidth(10)
context.setStrokeColor(color(1, 1, 1, 0.16))
for level in levels {
    context.move(to: CGPoint(x: 120, y: y(level)))
    context.addLine(to: CGPoint(x: 904, y: y(level)))
    context.strokePath()
}

// The melody: do1 on sol (warm), ze6 on re (cool), as thick rounded strokes.
context.setLineCap(.round)
context.setLineWidth(92)
context.setStrokeColor(color(0.98, 0.42, 0.38))
context.move(to: CGPoint(x: 210, y: y(7)))
context.addLine(to: CGPoint(x: 470, y: y(7)))
context.strokePath()
context.setStrokeColor(color(0.35, 0.86, 0.88))
context.move(to: CGPoint(x: 560, y: y(2)))
context.addLine(to: CGPoint(x: 814, y: y(2)))
context.strokePath()

// A small speech tail under the second note: it's for saying, not reading.
context.setFillColor(color(0.35, 0.86, 0.88))
context.move(to: CGPoint(x: 640, y: y(2) - 40))
context.addLine(to: CGPoint(x: 600, y: y(2) - 150))
context.addLine(to: CGPoint(x: 720, y: y(2) - 40))
context.closePath()
context.fillPath()

guard let image = context.makeImage(), CommandLine.arguments.count > 1 else { exit(1) }
let url = URL(fileURLWithPath: CommandLine.arguments[1])
guard let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil) else { exit(1) }
CGImageDestinationAddImage(destination, image, nil)
exit(CGImageDestinationFinalize(destination) ? 0 : 1)
