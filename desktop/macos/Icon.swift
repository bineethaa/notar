import AppKit

// Render the folder mark from the dashboard at the native Finder icon sizes.
let dest = URL(fileURLWithPath: CommandLine.arguments[1])
for points in [16,32,128,256,512] {
    for scale in [1,2] {
        let pixels = points * scale
        let rep = NSBitmapImageRep(bitmapDataPlanes:nil, pixelsWide:pixels, pixelsHigh:pixels,
            bitsPerSample:8, samplesPerPixel:4, hasAlpha:true, isPlanar:false,
            colorSpaceName:.deviceRGB, bytesPerRow:0, bitsPerPixel:0)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:rep)
        let transform = NSAffineTransform()
        transform.scale(by:CGFloat(pixels)/48)
        transform.concat()
        func box(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ r:CGFloat,_ top:NSColor,_ bottom:NSColor) {
            let shape=NSBezierPath(roundedRect:NSRect(x:x,y:y,width:w,height:h),xRadius:r,yRadius:r)
            NSGradient(starting:bottom,ending:top)!.draw(in:shape,angle:90)
            NSColor.white.withAlphaComponent(0.28).setStroke()
            shape.lineWidth=0.32
            shape.stroke()
        }
        box(3,3,42,42,10,.init(white:0.19,alpha:1),.black)
        NSGraphicsContext.saveGraphicsState()
        let shadow=NSShadow()
        shadow.shadowBlurRadius=CGFloat(pixels)*0.17
        shadow.shadowColor=NSColor.systemOrange
        shadow.set()
        box(10,10,28,20,4,.orange,.systemRed)
        NSGraphicsContext.restoreGraphicsState()
        for angle:CGFloat in [-12,9] {
            NSGraphicsContext.saveGraphicsState()
            let t=NSAffineTransform()
            t.translateX(by:24,yBy:25)
            t.rotate(byDegrees:angle)
            t.concat()
            box(-10,-9,20,20,2,.white,.lightGray)
            NSGraphicsContext.restoreGraphicsState()
        }
        box(8,8,32,17,5,.init(srgbRed:1,green:0.72,blue:0.32,alpha:1),.init(srgbRed:1,green:0.29,blue:0.02,alpha:1))
        NSColor.white.setStroke()
        for i in 0..<8 {
            let a=CGFloat(i)*CGFloat.pi/8
            let ray=NSBezierPath()
            ray.move(to:NSPoint(x:24-5*cos(a),y:16.5-5*sin(a)))
            ray.line(to:NSPoint(x:24+5*cos(a),y:16.5+5*sin(a)))
            ray.lineWidth=1.0
            ray.stroke()
        }
        NSGraphicsContext.restoreGraphicsState()
        let suffix = scale == 2 ? "@2x" : ""
        let file = dest.appendingPathComponent("icon_\(points)x\(points)\(suffix).png")
        try rep.representation(using:.png,properties:[:])!.write(to:file)
    }
}
