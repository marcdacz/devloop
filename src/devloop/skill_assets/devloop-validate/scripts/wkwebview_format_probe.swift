// wkwebview_format_probe.swift
//
// Answers one question with the product's own renderer: can WKWebView decode
// this image inside an <img>? Reads naturalWidth after load; zero means the
// decoder refused it. No network, no screenshots, no app build.
//
//   swift wkwebview_format_probe.swift <fixture-dir> <file> [<file> ...]
//
// Prints one line per file and exits 1 if any fixture failed.
// Generate real containers with the platform tool, e.g.
//   sips -s format heic source.png --out source.heic
//   sips -s format tiff source.png --out source.tiff
// Limits: a sips-produced single-image HEIC is not a camera file with
// auxiliary images; say so when recording the result.

import AppKit
import WebKit

final class Probe: NSObject {
    private let web: WKWebView
    private let base: URL
    private let names: [String]
    private var index = 0
    private var results: [(String, Int)] = []
    private let perFileTimeout: TimeInterval = 6

    init(base: URL, names: [String]) {
        self.base = base
        self.names = names
        self.web = WKWebView(frame: .init(x: 0, y: 0, width: 640, height: 400))
        super.init()
    }

    func start() { loadNext() }

    private func loadNext() {
        guard index < names.count else { return finish() }
        let name = names[index]
        web.loadHTMLString(
            "<html><body style=\"margin:0\"><img id=\"t\" src=\"\(name)\"></body></html>",
            baseURL: base
        )
        poll(name: name, deadline: Date().addingTimeInterval(perFileTimeout))
    }

    private func poll(name: String, deadline: Date) {
        web.evaluateJavaScript(
            "(function(){var i=document.getElementById('t');return i?i.naturalWidth:0})()"
        ) { value, error in
            let width = (value as? NSNumber)?.intValue ?? 0
            if width > 0 { return self.record(name: name, width: width) }
            if Date() > deadline {
                if let error { FileHandle.standardError.write("\(name): \(error)\n".data(using: .utf8)!) }
                return self.record(name: name, width: 0)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { self.poll(name: name, deadline: deadline) }
        }
    }

    private func record(name: String, width: Int) {
        results.append((name, width))
        index += 1
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { self.loadNext() }
    }

    private func finish() {
        for (name, width) in results {
            print("\(name)\t\(width > 0 ? "decoded \(width)px" : "FAILED")")
        }
        let failures = results.contains { $0.1 == 0 }
        NSApplication.shared.terminate(nil)
        exit(failures ? 1 : 0)
    }
}

guard CommandLine.arguments.count >= 3 else {
    FileHandle.standardError.write("usage: swift wkwebview_format_probe.swift <dir> <file> [<file> ...]\n".data(using: .utf8)!)
    exit(2)
}

let dir = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let names = Array(CommandLine.arguments.dropFirst(2))
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let probe = Probe(base: dir, names: names)
probe.start()

let guardDeadline = Date().addingTimeInterval(TimeInterval(names.count * 8 + 10))
while Date() < guardDeadline { RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.05)) }
print("timeout")
exit(3)
