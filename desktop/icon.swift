import AppKit
let path = CommandLine.arguments[1]
let canvas = NSImage(size:NSSize(width:1024,height:1024))
canvas.lockFocus()
let tile = NSBezierPath(roundedRect:NSMakeRect(84,84,856,856),xRadius:192,yRadius:192)
NSGradient(starting:NSColor(srgbRed:0.12,green:0.55,blue:0.89,alpha:1),ending:NSColor(srgbRed:0.03,green:0.21,blue:0.52,alpha:1))!.draw(in:tile,angle:-70)
let mark = NSImage(systemSymbolName:"atom",accessibilityDescription:nil)!.withSymbolConfiguration(.init(pointSize:510,weight:.regular))!
let white = mark.withSymbolConfiguration(.init(paletteColors:[.white]))!
white.draw(in:NSMakeRect(204,204,616,616))
canvas.unlockFocus()
for n in [16,32,128,256,512] {
    for scale in 1...2 {
        let side = n * scale
        let rep = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:side,pixelsHigh:side,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:rep)
        canvas.draw(in:NSMakeRect(0,0,CGFloat(side),CGFloat(side)))
        NSGraphicsContext.restoreGraphicsState()
        let file = "icon_\(n)x\(n)" + (scale == 2 ? "@2x" : "") + ".png"
        try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:path+"/"+file))
    }
}
