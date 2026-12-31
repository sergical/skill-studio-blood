import CoreServices
import Foundation

/// Hears from macOS of every change at some paths or below them, also at those where nothing is yet.
final class Watch {
    private(set) var paths: [String] = []
    private var stream: FSEventStreamRef?
    /// Those that hold the links on the way.
    private var folders: [any DispatchSourceFileSystemObject] = []
    /// Gets the paths that macOS names, and for a link that leads elsewhere the link.
    private let changed: ([String]) -> Void

    /// The number of the newest change on this Mac. What `follow` gets from before a look, so that nothing after that is missed.
    static var now: FSEventStreamEventId { FSEventsGetCurrentEventId() }

    init(changed: @escaping ([String]) -> Void) {
        self.changed = changed
        // macOS opens a file for every folder over each path. It gives an app 256, and watches nothing when they do not do.
        var room = rlimit()
        getrlimit(RLIMIT_NOFILE, &room)
        // Not more than 10,240 (`OPEN_MAX`): past that `posix_spawn` takes no pipe, and no command would start. Too many folders for it are told as not watched.
        room.rlim_cur = max(room.rlim_cur, min(room.rlim_max, 10_240))
        if setrlimit(RLIMIT_NOFILE, &room) != 0 { Log.program.error("no room for more open files") }
    }

    isolated deinit { stop() }

    /// Watches these paths in place of those before, and hears of what has happened there since then too. Answers whether macOS does it.
    func follow(_ new: [String], since: FSEventStreamEventId) -> Bool {
        guard stream == nil || new != paths else { return true }
        stop()
        // For a link macOS would watch the folder it leads to, and never tell when the link leads elsewhere.
        let isLink = Dictionary(grouping: new) { Self.lead($0) != nil }
        for (folder, links) in Dictionary(grouping: isLink[true] ?? [], by: { ($0 as NSString).deletingLastPathComponent }) {
            guard mind(links, in: folder) else { return refused() }
        }
        var context = FSEventStreamContext(
            version: 0, info: Unmanaged.passUnretained(self).toOpaque(), retain: nil, release: nil, copyDescription: nil)
        let heard: FSEventStreamCallback = { _, info, count, paths, flags, _ in
            let names = paths.assumingMemoryBound(to: UnsafePointer<CChar>.self)
            let events = (0..<count).map { (path: String(cString: names[$0]), flags: flags[$0]) }
            guard let info else { return }
            MainActor.assumeIsolated { Unmanaged<Watch>.fromOpaque(info).takeUnretainedValue().hear(events) }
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

    /// All that macOS tells of the paths comes in here. The end of what happened before is told as an event too. All others count, also those that name no path because macOS lost some.
    func hear(_ events: [(path: String, flags: FSEventStreamEventFlags)]) {
        let heard = events.filter { $0.flags & UInt32(kFSEventStreamEventFlagHistoryDone) == 0 }.map(\.path)
        if !heard.isEmpty { changed(heard) }
    }

    /// Hears when one of these links leads elsewhere, or their folder is another one. The folder is kept open and not the links, since it stays when they are replaced.
    /// It may be the home folder, where programs write all day: what changes no link there is no change.
    private func mind(_ links: [String], in folder: String) -> Bool {
        let file = open(folder, O_EVTONLY)
        guard file >= 0 else { return false }
        let source = DispatchSource.makeFileSystemObjectSource(fileDescriptor: file, eventMask: [.write, .rename, .delete], queue: .main)
        var before = links.map(Self.lead)
        source.setEventHandler { [weak self, unowned source] in
            let now = links.map(Self.lead)
            guard now != before || !source.data.isDisjoint(with: [.rename, .delete]) else { return }
            before = now
            // The next look has all of it watched anew, also when its paths are the same.
            self?.paths = []
            self?.changed(links)
        }
        source.setCancelHandler { close(file) }
        source.resume()
        folders.append(source)
        return true
    }

    /// Where a link leads. Nothing for what is no link.
    private static func lead(_ path: String) -> String? { try? FileManager.default.destinationOfSymbolicLink(atPath: path) }

    private func refused() -> Bool {
        Log.program.error("the disk is not watched")
        stop()
        return false
    }

    private func stop() {
        paths = []
        folders.forEach { $0.cancel() }
        folders = []
        guard let stream else { return }
        FSEventStreamStop(stream)
        FSEventStreamInvalidate(stream)
        FSEventStreamRelease(stream)
        self.stream = nil
    }
}
