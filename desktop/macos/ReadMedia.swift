import Foundation
import Vision
import PDFKit
import AppKit
import ImageIO

let deep=CommandLine.arguments.contains("--deep")
let preview=CommandLine.arguments.contains("--preview")
let vision=CommandLine.arguments.contains("--vision") || preview
struct Page: Encodable {
    var jpeg:String? = nil
    var text:String
    var labels:[String]
    var weak:Bool
}
enum Failure:Error {case unreadable}

// The model receives a freshly rendered JPEG, never file metadata. Mask
// recognized lines containing common identifiers before encoding the image.
func modelFrame(_ image:CGImage, _ words:[VNRecognizedTextObservation]) throws -> String {
    let scale=min(1,1600.0/Double(max(image.width,image.height)))
    let w=max(1,Int(Double(image.width)*scale)),h=max(1,Int(Double(image.height)*scale))
    guard let ctx=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else {throw Failure.unreadable}
    ctx.setFillColor(gray:1,alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:w,height:h))
    ctx.draw(image,in:CGRect(x:0,y:0,width:w,height:h))
    ctx.setFillColor(gray:0,alpha:1)
    for observation in words {
        let text=observation.topCandidates(1).first?.string ?? ""
        if text.range(of:#"(?i)@|\d{6,}|[A-Z]{2}\d{2}[A-Z0-9]{8,}|password|api[_ -]?key|secret|token"#,options:.regularExpression) != nil {
            ctx.fill(VNImageRectForNormalizedRect(observation.boundingBox,w,h).insetBy(dx:-5,dy:-5))
        }
    }
    guard let cg=ctx.makeImage(),let bytes=NSBitmapImageRep(cgImage:cg).representation(using:.jpeg,properties:[.compressionFactor:0.83]) else {throw Failure.unreadable}
    return bytes.base64EncodedString()
}

func read(_ image:CGImage,_ orientation:CGImagePropertyOrientation = .up) throws -> Page {
    if preview { return Page(jpeg:try modelFrame(image,[]),text:"",labels:[],weak:true) }
    let request=VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection=true
    request.automaticallyDetectsLanguage=true
    request.minimumTextHeight=0
    let handler=VNImageRequestHandler(cgImage:image,orientation:orientation,options:[:])
    try handler.perform([request])
    let words=(request.results ?? []).compactMap{$0.topCandidates(1).first}
    let visual=VNClassifyImageRequest()
    try? handler.perform([visual])
    let labels=(visual.results ?? []).filter{$0.confidence >= 0.45}.prefix(6).map{$0.identifier}
    return Page(jpeg:vision ? try modelFrame(image,preview ? [] : (request.results ?? [])) : nil,text:words.map{$0.string}.joined(separator:"\n"),labels:labels,
                weak:words.isEmpty || words.contains{$0.confidence<0.65})
}

func render(_ page:PDFPage) throws -> CGImage {
    let bounds=page.bounds(for:.mediaBox)
    let scale=min(4,3600/max(bounds.width,bounds.height))
    guard bounds.width>0, bounds.height>0, let ctx=CGContext(data:nil,
        width:Int(bounds.width*scale),height:Int(bounds.height*scale),bitsPerComponent:8,bytesPerRow:0,
        space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)
        else {throw Failure.unreadable}
    ctx.setFillColor(gray:1,alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:ctx.width,height:ctx.height))
    ctx.scaleBy(x:scale,y:scale)
    ctx.translateBy(x:-bounds.minX,y:-bounds.minY)
    page.draw(with:.mediaBox,to:ctx)
    guard let image=ctx.makeImage() else {throw Failure.unreadable}
    return image
}

func process(_ url:URL) throws -> [Page] {
    if url.pathExtension.lowercased()=="pdf" {
        guard let doc=PDFDocument(url:url),!doc.isLocked,doc.pageCount>0 else {throw Failure.unreadable}
        return try (0..<(preview ? 1 : doc.pageCount)).map{ i in try autoreleasepool {
            guard let page=doc.page(at:i) else {throw Failure.unreadable}
            let text=(page.string ?? "").trimmingCharacters(in:.whitespacesAndNewlines)
            if !deep && text.count>=40 {return Page(text:text,labels:[],weak:false)}
            var result=try read(render(page))
            if deep && !text.isEmpty {
                let lines=Set(text.components(separatedBy:.newlines).map{$0.trimmingCharacters(in:.whitespaces)})
                let extra=result.text.components(separatedBy:.newlines).filter{!lines.contains($0.trimmingCharacters(in:.whitespaces))}
                result.text=([text]+extra).joined(separator:"\n")
                if extra.isEmpty {result.weak=false}
            } else if result.text.isEmpty {result.text=text}
            return result
        }}
    }
    guard let src=CGImageSourceCreateWithURL(url as CFURL,nil) else {throw Failure.unreadable}
    let n=CGImageSourceGetCount(src)
    guard n>0 else {throw Failure.unreadable}
    return try (0..<(preview ? 1 : n)).map{ i in try autoreleasepool {
        guard let image=CGImageSourceCreateImageAtIndex(src,i,nil) else {throw Failure.unreadable}
        let meta=CGImageSourceCopyPropertiesAtIndex(src,i,nil) as? [String:Any]
        let rotation=meta?[kCGImagePropertyOrientation as String] as? UInt32 ?? 1
        return try read(image,CGImagePropertyOrientation(rawValue:rotation) ?? .up)
    }}
}
do {
    let pages=try process(URL(fileURLWithPath:CommandLine.arguments[1]))
    FileHandle.standardOutput.write(try JSONEncoder().encode(pages))
} catch {exit(1)}
