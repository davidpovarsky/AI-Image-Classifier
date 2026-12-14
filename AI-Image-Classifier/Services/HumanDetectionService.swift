import CoreGraphics
import CoreML
import ImageIO
import Vision

nonisolated struct HumanDetectionService: Sendable {
    enum DetectionError: Error { case visionFailed }

    #if targetEnvironment(simulator)
    // Simulator Vision can select an Espresso MPSGraph backend that is absent
    // from the runtime. Keep the original detector and use each stage's CPU
    // only when Vision reports it as a supported device.
    private func configureSimulator(_ request: VNRequest) throws {
        for (stage, devices) in try request.supportedComputeStageDevices {
            for case .cpu(let cpu) in devices {
                request.setComputeDevice(.cpu(cpu), for: stage)
                break
            }
        }
    }
    #endif

    func detect(in image: CGImage, orientation: CGImagePropertyOrientation) throws -> [HumanDetection] {
        let request = VNDetectHumanRectanglesRequest()
        request.upperBodyOnly = false
        do {
            #if targetEnvironment(simulator)
            try configureSimulator(request)
            #endif
            try VNImageRequestHandler(cgImage: image, orientation: orientation).perform([request])
        } catch {
            throw DetectionError.visionFailed
        }
        return (request.results ?? []).map {
            HumanDetection(
                id: UUID(),
                confidence: $0.confidence,
                boundingBox: $0.boundingBox,
                source: .humanRectangle
            )
        }
    }

    func detectFaces(in image: CGImage, orientation: CGImagePropertyOrientation) throws -> [HumanDetection] {
        let request = VNDetectFaceRectanglesRequest()
        #if targetEnvironment(simulator)
        try configureSimulator(request)
        #endif
        try VNImageRequestHandler(cgImage: image, orientation: orientation).perform([request])
        return (request.results ?? []).map { observation in
            let face = observation.boundingBox
            let expanded = CGRect(
                x: face.minX - face.width * 0.75,
                y: face.minY - face.height * 3.5,
                width: face.width * 2.5,
                height: face.height * 5
            ).clampedToUnitSquare
            return HumanDetection(
                id: UUID(),
                confidence: observation.confidence,
                boundingBox: expanded,
                source: .faceFallback
            )
        }
    }
}

nonisolated extension CGRect {
    var clampedToUnitSquare: CGRect {
        intersection(CGRect(x: 0, y: 0, width: 1, height: 1))
    }
}
