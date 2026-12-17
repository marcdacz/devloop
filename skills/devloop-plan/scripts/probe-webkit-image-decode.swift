// Probe whether the macOS WKWebView decodes given image files, without touching product code.
//
// Build and run (Xcode toolchain is required for swiftc):
//   DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer swiftc -O probe.swift -o probe
//   ./probe /path/to/fixture-dir a.heic b.tiff c.avif d.png
//
// Output: one line per file, "<name> decoded <width>px" or "<name> REFUSED".
// Exit code 1 if any file was refused, so it can be used directly as a check.
//
// Use it before promising that a format displays, and before deciding a later task must
// build a decode pipeline. Say in the plan what this probe does NOT cover: synthetic
// single-image fixtures, one OS version, and only the formats you passed.

import AppKit
import WebKit

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(2)
}

guard CommandLine.arguments.count >= 3 else {
    fail("usage: probe <fixture-dir> <file> [file ...]")
}

let base = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let names = Array(CommandLine.arguments.dropFirst(2))
var results: [(String, Int)] = []
var index = 0

final class Probe: NSObject {
    let web: WKWebView

    override init() {
        web = WKWebView(frame: .init(x: 0, y: 0, width: 640, height: 400))
        super.init()
    }

    func loadNext() {
        guard index < names.count else {
            finish()
            return
        }
        let name = names[index]
        web.loadHTMLString(
            "<html><body><img id='t' src='\(name)'></body></html>",
            baseURL: base
        )
        poll(name: name, deadline: Date().addingTimeInterval(8))
    }

    // naturalWidth stays 0 until the decoder succeeds, so polling it distinguishes
    // "not loaded yet" from "format refused" - a load callback alone cannot.
    func poll(name: String, deadline: Date) {
        web.evaluateJavaScript(
            "(function(){var i=document.getElementById('t');return i?i.naturalWidth:0})()"
        ) { value, _ in
            let width = (value as? NSNumber)?.intValue ?? 0
            if width > 0 || Date() > deadline {
                results.append((name, width))
                index += 1
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { self.loadNext() }
                return
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
                self.poll(name: name, deadline: deadline)
            }
        }
    }

    func finish() {
        for (name, width) in results {
            print(width > 0 ? "\(name) decoded \(width)px" : "\(name) REFUSED")
        }
        exit(results.contains { $0.1 == 0 } ? 1 : 0)
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)  // no window, no focus steal, no screenshots
let probe = Probe()
probe.loadNext()
let bail = Date().addingTimeInterval(120)
while Date() < bail {
    RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.05))
}
fail("timeout waiting for WKWebView")
