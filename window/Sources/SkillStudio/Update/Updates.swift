import Foundation
import Observation
import Sparkle

/// Whether there is a newer Skill Studio, and what becomes of it once the person says so. What Sparkle does stands in `Installer`.
@Observable
final class Updates {
    /// A version by both its names. The build number is the one that Sparkle compares, and differs also where the other is the same.
    nonisolated struct Offer: Hashable, Sendable { var version, build: String }

    /// What the person waits for. Only a press sets it, and only its answer or Cancel ends it. Whatever Sparkle asks is answered from it
    /// alone, and for this one version: docs/parity/ship-app.md has the table.
    enum Wish: Hashable { case nothing, look, install(Offer) }

    /// What the line shows.
    enum Stage: Hashable {
        case quiet
        /// The person asked. A check that the app makes by itself is not shown.
        case looking
        /// The answer to a press, when there is nothing to install.
        case nothing(String)
        /// It waits for a press. `cameBetween` when the last press was for another one.
        case found(Offer, cameBetween: Bool)
        /// How much of it is here, once that is known.
        case loading(Offer, Double?)
        /// All of it is here, and is checked and put in the place of this one. From here on nothing is cancelled. Then the app opens again.
        case installing(Offer)
        case failed(String)
        case notInstalled
    }

    private(set) var stage = Stage.quiet
    let copy: Copy
    /// Nothing in an app that was not built for people: it has no list of versions.
    @ObservationIgnored private var installer: Installer?
    @ObservationIgnored private(set) var wish = Wish.nothing

    let isOffered: Bool

    convenience init(bundle: Bundle = .main) {
        self.init(copy: Copy(of: bundle), isOffered: bundle.object(forInfoDictionaryKey: "SUFeedURL") != nil) {
            SPUUpdater(hostBundle: bundle, applicationBundle: bundle, userDriver: $0, delegate: $0)
        }
    }

    init(copy: Copy, isOffered: Bool, engine: (Installer) -> any UpdateEngine) {
        (self.copy, self.isOffered) = (copy, isOffered)
        // From the disk image nothing can be updated, so nothing is asked either.
        if isOffered, copy.place != .notInstalled { installer = Installer(updates: self, engine: engine) }
    }

    /// Looks now, and again every four hours, unless the person did not want that in the old app.
    func start() {
        guard isOffered else { return }
        if copy.place == .notInstalled { stage = .notInstalled } else { installer?.start(byItself: looksByItself) }
    }

    /// Sparkle keeps the choice in the app's own settings, under this name. Until there is one, the switch of the old app counts.
    var looksByItself: Bool {
        get { UserDefaults.standard.object(forKey: "SUEnableAutomaticChecks") as? Bool ?? !Self.wasTurnedOff() }
        set { installer?.looksByItself = newValue }
    }

    /// Whether this copy of the app can look for new versions at all.
    var canLookByItself: Bool { installer != nil }

    /// The old app's switch "Update automatically".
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
        (stage, wish) = (.looking, .look)
        installer.begin()
    }

    /// One press does it all, for the version that the line shows: the list is read again, it is loaded and checked, and the app opens as that one.
    func update(_ offer: Offer) {
        guard case .found(offer, _) = stage, let installer, copy.place != .homebrew else { return }
        (stage, wish) = (.loading(offer, nil), .install(offer))
        installer.begin()
    }

    /// Ends what the person waits for. A check of the app's own goes on unseen.
    func cancel() {
        if case .install(let offer) = wish { stage = .found(offer, cameBetween: false) } else { stage = .quiet }
        wish = .nothing
        installer?.cancel()
    }

    /// The person read it. What was found is told again with the next check.
    func close() { stage = .quiet }

    // What the installer tells.

    func wants(_ offer: Offer) -> Bool { wish == .install(offer) }

    /// Goes on when it is the one that was pressed for. Any other waits for a press of its own.
    func found(_ offer: Offer) {
        if wants(offer) { return }
        if case .install = wish { stage = .found(offer, cameBetween: true) } else { stage = .found(offer, cameBetween: false) }
        wish = .nothing
    }

    func loaded(_ part: Double?, of offer: Offer) {
        if wants(offer) { stage = .loading(offer, part) }
    }

    func isHere(_ offer: Offer) {
        if wants(offer) { stage = .installing(offer) }
    }

    /// A check is over without a new version.
    func ended(_ end: End) {
        let wasAsked = wish != .nothing
        wish = .nothing
        switch end {
        case .nothing(let words): if wasAsked { stage = .nothing(words) } else if case .found = stage { stage = .quiet }
        // An own check that fails is tried again in four hours, and what was found stays.
        case .trouble(let words): if wasAsked { stage = .failed(words) }
        }
    }

    enum End { case nothing(String), trouble(String) }
}
