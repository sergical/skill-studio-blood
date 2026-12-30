import CoreServices
import Foundation

/// Hears from macOS of every change at some paths or below them, also at those where nothing is yet.
final class Watch {
    private var paths: [String] = []
    private var stream: FSEventStreamRef?
    private var links: [any DispatchSourceFileSystemObject] = []
    private let changed: () -> Void

    /// The number of the newest change on this Mac. What `follow` gets from before a look, so that nothing after that is missed.
    static var now: FSEventStreamEventId { FSEventsGetCurrentEventId() }

    init(changed: @escaping () -> Void) {
        self.changed = changed
        // macOS opens a file for every folder over each path. It gives an app 256, and watches nothing when they do not do.
        var room = rlimit()
        getrlimit(RLIMIT_NOFILE, &room)
        room.rlim_cur = max(room.rlim_cur, min(room.rlim_max, 50_000))
        if setrlimit(RLIMIT_NOFILE, &room) != 0 { Log.program.error("no room for more open files") }
    }

    isolated deinit { stop() }

    /// Watches these paths in place of those before, and hears of what has happened there since then too. Answers whether macOS does it.
    func follow(_ new: [String], since: FSEventStreamEventId) -> Bool {
        guard stream == nil || new != paths else { return true }
        stop()
        // For a link macOS would watch the folder it leads to, and never tell when the link leads elsewhere.
        let isLink = Dictionary(grouping: new) { (try? FileManager.default.destinationOfSymbolicLink(atPath: $0)) != nil }
        for path in isLink[true] ?? [] {
            let file = open(path, O_SYMLINK | O_EVTONLY)
            guard file >= 0 else { return refused() }
            let link = DispatchSource.makeFileSystemObjectSource(fileDescriptor: file, eventMask: [.delete, .rename], queue: .main)
            link.setEventHandler { [weak self] in self?.changed() }
            link.setCancelHandler { close(file) }
            link.resume()
            links.append(link)
        }
        var context = FSEventStreamContext(
            version: 0, info: Unmanaged.passUnretained(self).toOpaque(), retain: nil, release: nil, copyDescription: nil)
        // The end of what happened before is told as an event too. All others count, also those that name no path because macOS lost some.
        let heard: FSEventStreamCallback = { _, info, count, _, flags, _ in
            guard let info, (0..<count).contains(where: { flags[$0] & UInt32(kFSEventStreamEventFlagHistoryDone) == 0 }) else { return }
            MainActor.assumeIsolated { Unmanaged<Watch>.fromOpaque(info).takeUnretainedValue().changed() }
        }
        // The root of each path is watched, because a folder above it that is moved away is no change below it.
        let flags = kFSEventStreamCreateFlagFileEvents | kFSEventStreamCreateFlagWatchRoot
        stream = FSEventStreamCreate(nil, heard, &context, (isLink[false] ?? []) as CFArray, since, 0.1, UInt32(flags))
        guard let stream else { return refused() }
        FSEventStreamSetDispatchQueue(stream, .main)
        guard FSEventStreamStart(stream) else { return refused() }
        paths = new
        return true
    }

    private func refused() -> Bool {
        Log.program.error("the disk is not watched")
        stop()
        return false
    }

    private func stop() {
        paths = []
        links.forEach { $0.cancel() }
        links = []
        guard let stream else { return }
        FSEventStreamStop(stream)
        FSEventStreamInvalidate(stream)
        FSEventStreamRelease(stream)
        self.stream = nil
    }
}
