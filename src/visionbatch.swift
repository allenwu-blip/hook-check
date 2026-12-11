// visionbatch：一个进程处理一批图，输出一行一个 JSON（OCR 行、人脸、人体、动物、显著区域）。
// 用法：visionbatch img1.png img2.png ...   坐标是像素，原点左上。
// 一次进程跑完整批，别每帧起一个子进程（每个子进程都要重新加载 Vision 模型，慢，macOS 上也会占系统资源）。
import Foundation
import Vision
import AppKit

func boxPx(_ b: CGRect, _ W: CGFloat, _ H: CGFloat) -> [Int] {
    return [Int((b.minX * W).rounded()), Int(((1 - b.maxY) * H).rounded()), Int((b.maxX * W).rounded()), Int(((1 - b.minY) * H).rounded())]
}
for path in CommandLine.arguments.dropFirst() {
    var out: [String: Any] = ["path": path]
    guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        out["error"] = "no image"; print(String(data: try! JSONSerialization.data(withJSONObject: out), encoding: .utf8)!); continue
    }
    let W = CGFloat(cg.width), H = CGFloat(cg.height)
    out["w"] = cg.width; out["h"] = cg.height
    var lines: [[String: Any]] = []
    let ocr = VNRecognizeTextRequest { r, _ in
        for obs in (r.results as? [VNRecognizedTextObservation]) ?? [] {
            guard let c = obs.topCandidates(1).first else { continue }
            lines.append(["box": boxPx(obs.boundingBox, W, H), "text": c.string, "conf": Double(c.confidence)])
        }
    }
    ocr.recognitionLevel = .accurate
    ocr.recognitionLanguages = ["zh-Hans", "en-US"]
    ocr.usesLanguageCorrection = true
    ocr.minimumTextHeight = 0.006
    var faces: [[String: Any]] = []
    let fr = VNDetectFaceRectanglesRequest { r, _ in
        for o in (r.results as? [VNFaceObservation]) ?? [] { faces.append(["box": boxPx(o.boundingBox, W, H), "conf": Double(o.confidence)]) }
    }
    var humans: [[String: Any]] = []
    let hr = VNDetectHumanRectanglesRequest { r, _ in
        for o in (r.results as? [VNHumanObservation]) ?? [] { humans.append(["box": boxPx(o.boundingBox, W, H), "conf": Double(o.confidence)]) }
    }
    hr.upperBodyOnly = false
    var animals: [[String: Any]] = []
    let ar = VNRecognizeAnimalsRequest { r, _ in
        for o in (r.results as? [VNRecognizedObjectObservation]) ?? [] {
            animals.append(["box": boxPx(o.boundingBox, W, H), "label": o.labels.first?.identifier ?? "", "conf": Double(o.confidence)])
        }
    }
    var salient: [[String: Any]] = []
    let sr = VNGenerateAttentionBasedSaliencyImageRequest { r, _ in
        for o in (r.results as? [VNSaliencyImageObservation]) ?? [] {
            for s in o.salientObjects ?? [] { salient.append(["box": boxPx(s.boundingBox, W, H), "conf": Double(s.confidence)]) }
        }
    }
    let h = VNImageRequestHandler(cgImage: cg)
    do { try h.perform([ocr, fr, hr, ar, sr]) } catch { out["error"] = "\(error)" }
    out["ocr"] = lines; out["faces"] = faces; out["humans"] = humans; out["animals"] = animals; out["salient"] = salient
    print(String(data: try! JSONSerialization.data(withJSONObject: out), encoding: .utf8)!)
    fflush(stdout)
}
