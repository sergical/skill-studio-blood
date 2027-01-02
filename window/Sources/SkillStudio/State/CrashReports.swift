import Foundation

/// Sends where the app or its program crashed, if the person has switched that on. macOS writes a report of each crash on this Mac,
/// so nothing runs in the app to catch one. Only what `Crash` names is taken from it: never a message, a path, a name or an ID of the Mac.
final class CrashReports {
    /// Where they go: the address of our project at Sentry, with its public key. Nothing in an app that was not built for people.
    private let address: URL?
    private let folder: URL
    private let kept: UserDefaults
    /// Only what crashed after the switch was turned on is sent, and each crash once.
    private static let since = "sendsCrashesSince"

    init(address: URL? = Bundle.main.object(forInfoDictionaryKey: "CrashReportAddress").flatMap { ($0 as? String).flatMap(URL.init) },
         folder: URL = URL.libraryDirectory.appending(path: "Logs/DiagnosticReports"), kept: UserDefaults = .standard) {
        (self.address, self.folder, self.kept) = (address, folder, kept)
    }

    var isOffered: Bool { address != nil }
    var isOn: Bool {
        get { kept.object(forKey: Self.since) != nil }
        set { if newValue != isOn { kept.set(newValue ? Date.now : nil, forKey: Self.since) } }
    }

    /// Sends what is new. What did not arrive is tried again at the next start.
    func send() async {
        guard let address, let since = kept.object(forKey: Self.since) as? Date else { return }
        let folder = folder
        let new = await Task.detached { Self.reports(in: folder, after: since) }.value
        for (written, crash) in new.suffix(5) {
            guard isOn, await Self.send(crash, to: address) else { return }
            kept.set(written, forKey: Self.since)
        }
    }

    /// The reports of this app and of the program inside it, the oldest first.
    nonisolated static func reports(in folder: URL, after since: Date) -> [(Date, Crash)] {
        let files = (try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: [.contentModificationDateKey])) ?? []
        return files.compactMap { file -> (Date, Crash)? in
            guard file.pathExtension == "ips", file.lastPathComponent.lowercased().hasPrefix("skill"),
                  let written = try? file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate, written > since,
                  let text = try? Data(contentsOf: file), let crash = Crash(text) else { return nil }
            return (written, crash)
        }.sorted { $0.0 < $1.0 }
    }

    nonisolated private static func send(_ crash: Crash, to address: URL) async -> Bool {
        guard let key = address.user(), let host = address.host(), let scheme = address.scheme, let event = try? JSONEncoder().encode(crash.event) else { return false }
        let port = address.port.map { ":\($0)" } ?? ""
        var request = URLRequest(url: URL(string: "\(scheme)://\(host)\(port)/api/\(address.lastPathComponent)/envelope/")!)
        request.httpMethod = "POST"
        // Else macOS puts the languages and the build of this Mac there.
        for (name, value) in ["X-Sentry-Auth": "Sentry sentry_version=7, sentry_client=skill-studio/1, sentry_key=\(key)", "User-Agent": "skill-studio",
                              "Accept-Language": "en", "Content-Type": "application/x-sentry-envelope"] { request.setValue(value, forHTTPHeaderField: name) }
        request.httpBody = Data(#"{"event_id":"\#(crash.event.event_id)"}"#.utf8) + Data("\n{\"type\":\"event\",\"length\":\(event.count)}\n".utf8) + event + Data("\n".utf8)
        let session = URLSession(configuration: .ephemeral, delegate: Straight(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        guard let (_, answer) = try? await session.data(for: request) else { return false }
        return (answer as? HTTPURLResponse).map { 200..<300 ~= $0.statusCode } ?? false
    }

    /// Follows no redirect: the page of a hotel's network that asks to sign in would look like an answer.
    nonisolated private final class Straight: NSObject, URLSessionTaskDelegate {
        // With a callback: on the `async` form the compiler of Xcode 27.3 crashes.
        func urlSession(_: URLSession, task _: URLSessionTask, willPerformHTTPRedirection _: HTTPURLResponse, newRequest _: URLRequest,
                        completionHandler: @escaping @Sendable (URLRequest?) -> Void) { completionHandler(nil) }
    }
}

/// What is sent of one crash.
nonisolated struct Crash {
    struct Event: Encodable {
        struct Frame: Encodable { var instruction_addr, image_addr, package: String; var function: String?; var in_app: Bool }
        struct Stack: Encodable { var frames: [Frame] }
        struct Mechanism: Encodable { var type = "macos"; var handled = false }
        struct Fault: Encodable { var type, value: String; var mechanism = Mechanism(); var stacktrace: Stack }
        struct Faults: Encodable { var values: [Fault] }
        struct System: Encodable { var name = "macOS"; var version: String }
        struct Device: Encodable { var arch: String }
        struct Contexts: Encodable { var os: System; var device: Device }
        struct Image: Encodable { var type = "macho"; var debug_id, image_addr, code_file, arch: String; var image_size: UInt64 }
        struct Images: Encodable { var images: [Image] }
        struct User: Encodable { var geo: [String: String] = [:] }

        var event_id: String
        var timestamp: Double
        var platform = "cocoa"
        var level = "fatal"
        var release: String?
        var environment: String
        var tags: [String: String]
        var contexts: Contexts
        var exception: Faults
        var debug_meta: Images
        /// Empty, so that Sentry does not work out a place from the connection.
        var user = User()
    }

    var event: Event

    /// The parts of macOS's report that are read, and no others.
    private struct Head: Decodable { var timestamp: String }
    private struct Report: Decodable {
        struct Fault: Decodable { var type: String; var signal: String? }
        struct System: Decodable { var train: String }
        struct Bundle: Decodable { var CFBundleShortVersionString, CFBundleIdentifier: String? }
        struct Frame: Decodable { var imageOffset: UInt64; var imageIndex: Int; var symbol: String? }
        struct Thread: Decodable { var frames: [Frame] }
        struct Image: Decodable { var base: UInt64; var size: UInt64?; var uuid: String; var path, name, arch: String? }
        var procPath: String
        var cpuType: String
        var osVersion: System
        var bundleInfo: Bundle?
        var exception: Fault
        var faultingThread: Int?
        var lastExceptionBacktrace: [Frame]?
        var threads: [Thread]
        var usedImages: [Image]
    }

    /// Nothing for a report of another program, as the earlier app and a command from npm are, or one that cannot be read.
    init?(_ text: Data, version: String? = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) {
        guard let line = text.firstIndex(of: 10), let head = try? JSONDecoder().decode(Head.self, from: text[..<line]),
              let report = try? JSONDecoder().decode(Report.self, from: text[text.index(after: line)...]) else { return nil }
        let isWindow = report.procPath.hasSuffix(".app/Contents/MacOS/SkillStudio")
        guard isWindow || report.procPath.hasSuffix(".app/Contents/Helpers/skill-studio") else { return nil }
        let time = DateFormatter()
        (time.locale, time.dateFormat) = (Locale(identifier: "en_US_POSIX"), "yyyy-MM-dd HH:mm:ss.SS Z")

        func hex(_ number: UInt64) -> String { "0x" + String(number, radix: 16) }
        // The last call comes first there, and last at Sentry.
        let stack = report.lastExceptionBacktrace ?? report.faultingThread.flatMap { report.threads.indices.contains($0) ? report.threads[$0].frames : nil } ?? []
        var used: [Int] = []
        let frames = stack.reversed().compactMap { frame -> Event.Frame? in
            guard report.usedImages.indices.contains(frame.imageIndex) else { return nil }
            let image = report.usedImages[frame.imageIndex]
            let isOurs = image.path == report.procPath
            if !used.contains(frame.imageIndex) { used.append(frame.imageIndex) }
            return .init(instruction_addr: hex(image.base &+ frame.imageOffset), image_addr: hex(image.base), package: image.name ?? "", function: isOurs ? nil : frame.symbol, in_app: isOurs)
        }
        let release = (isWindow ? report.bundleInfo?.CFBundleShortVersionString : nil) ?? version
        event = Event(
            event_id: UUID().uuidString.replacing("-", with: "").lowercased(), timestamp: (time.date(from: head.timestamp) ?? .now).timeIntervalSince1970,
            release: release.map { "skill-studio-mac@\($0)" }, environment: release?.contains("-rc.") == true ? "trial" : "production", tags: ["program": isWindow ? "window" : "command"],
            contexts: .init(os: .init(version: report.osVersion.train.replacing("macOS ", with: "")), device: .init(arch: report.cpuType)),
            exception: .init(values: [.init(type: report.exception.type, value: report.exception.signal ?? "", stacktrace: .init(frames: frames))]),
            debug_meta: .init(images: used.map { at in
                let image = report.usedImages[at]
                return .init(debug_id: image.uuid, image_addr: hex(image.base), code_file: image.name ?? "", arch: image.arch ?? "", image_size: image.size ?? 0)
            }))
    }
}
