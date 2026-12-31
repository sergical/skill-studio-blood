import Foundation
import Observation

/// Whether there is a newer Skill Studio, and what becomes of it once the person says so. What Sparkle does stands in `Installer`.
@Observable
final class Updates {
    enum Stage: Hashable {
        case quiet
        /// The person asked. A check that the app makes by itself is not shown.
        case looking
        /// The answer to a press, when there is nothing to install.
        case nothing(String)
        case found(String)
        /// How much of it is here, once that is known.
        case loading(String, Double?)
        /// All of it is here, and is checked and put in the place of this one. From here on nothing is cancelled. Then the app opens again.
        case installing(String)
        case failed(String)
        case notInstalled
    }

    private(set) var stage = Stage.quiet
    let copy: Copy
    /// Nothing in an app that was not built for people: it has no list of versions.
    @ObservationIgnored private var installer: Installer?
    /// Whether the person waits for the answer of the check that runs, so that it is told also when there is nothing new.
    @ObservationIgnored private(set) var isAsked = false
    /// Whether the person pressed Update, and the check that runs goes on to the end.
    private(set) var isWanted = false
    /// The newer version that was found last.
    @ObservationIgnored private var newer: String?

    let isOffered: Bool

    init(bundle: Bundle = .main) {
        copy = Copy(of: bundle)
        isOffered = bundle.object(forInfoDictionaryKey: "SUFeedURL") != nil
        // From the disk image nothing can be updated, so nothing is asked either.
        if isOffered, copy.place != .notInstalled { installer = Installer(bundle: bundle, updates: self) }
    }

    /// Looks now, and again every four hours, unless the person did not want that in the old app.
    func start() {
        guard isOffered else { return }
        if copy.place == .notInstalled { stage = .notInstalled } else { installer?.start(byItself: !Self.wasTurnedOff()) }
    }

    /// The old app's switch "Update automatically", which this one does not have yet.
    private static func wasTurnedOff() -> Bool {
        let file = URL(filePath: NSHomeDirectory()).appending(path: ".agents/skill-studio.json")
        let told = (try? Data(contentsOf: file)).flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]
        return told?["automatic_app_updates_disabled"] as? Bool ?? false
    }

    var canLook: Bool {
        switch stage {
        case .looking, .loading, .installing: false
        default: true
        }
    }

    func look() {
        guard canLook else { return }
        guard let installer else { return stage = .notInstalled }
        (stage, isAsked) = (.looking, true)
        installer.look()
    }

    /// One press does it all: the list is read again, the new version is loaded and checked, and the app opens as that one.
    func update() {
        guard canLook, let newer, let installer, copy.place != .homebrew else { return }
        (stage, isAsked, isWanted) = (.loading(newer, nil), true, true)
        installer.look()
    }

    /// Ends what the person waits for. A check of the app's own goes on unseen.
    func cancel() {
        let wasWanted = isWanted
        (isAsked, isWanted) = (false, false)
        stage = wasWanted ? newer.map(Stage.found) ?? .quiet : .quiet
        installer?.cancel()
    }

    /// The person read it. What was found is told again with the next check.
    func close() { stage = .quiet }

    // What the installer tells.

    /// Whether to go on with it.
    func found(_ version: String) -> Bool {
        newer = version
        if isWanted { stage = .loading(version, nil) } else { stage = .found(version) }
        return isWanted
    }

    func loaded(_ part: Double?) {
        guard isWanted, let newer else { return }
        stage = .loading(newer, part)
    }

    func isHere() {
        if let newer { stage = .installing(newer) }
    }

    /// A check is over: nothing newer, or a trouble, or it was found and waits for a press.
    func ended(_ end: End) {
        let wasAsked = isAsked
        (isAsked, isWanted) = (false, false)
        switch end {
        case .told: break
        case .nothing(let words): if wasAsked { stage = .nothing(words) } else if case .found = stage { stage = .quiet }
        // An own check that fails is tried again in four hours, and what was found stays.
        case .trouble(let words): if wasAsked { stage = .failed(words) }
        }
    }

    enum End { case told, nothing(String), trouble(String) }
}
