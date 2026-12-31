import Foundation
import Sparkle
import os

/// What `Installer` needs of Sparkle's `SPUUpdater`. Tests have a stand-in for it.
protocol UpdateEngine: AnyObject {
    /// While it is on, Sparkle starts nothing that it is asked for, and does not say so. It is also on for the moment in which Sparkle sets its clock
    /// for the next check, right after the start and after each check.
    var sessionInProgress: Bool { get }
    var automaticallyChecksForUpdates: Bool { get set }
    /// Does nothing the second time.
    func start() throws
    func checkForUpdates()
    func checkForUpdatesInBackground()
    /// Calls after each change of `sessionInProgress`, when Sparkle has done all it does in that moment: it may start a check of its own right after the clock.
    func onSession(_ call: @escaping @MainActor @Sendable () -> Void) -> NSKeyValueObservation?
}

extension SPUUpdater: UpdateEngine {
    func onSession(_ call: @escaping @MainActor @Sendable () -> Void) -> NSKeyValueObservation? {
        observe(\.sessionInProgress) { _, _ in Task { @MainActor in call() } }
    }
}

/// Sparkle, which finds, loads, checks and installs a new version, without its own windows: `Updates` holds what is shown and what the person wants.
final class Installer: NSObject {
    private unowned let updates: Updates
    private var sparkle: (any UpdateEngine)!
    private var watch: NSKeyValueObservation?
    /// What Sparkle gave to end the part that runs, if that part can be ended.
    private var stop: (() -> Void)?
    /// A new press must wait for the cancelled check to finish, even when it asks for the same build.
    private var cancelled = false
    /// What the check that runs has found.
    private var offer: Updates.Offer?
    private var (size, here) = (UInt64(0), UInt64(0))
    private static let log = Logger(subsystem: "dev.skill-studio.window", category: "update")
    private var stays: String { "Skill Studio \(updates.copy.version) stays as it is." }

    init(updates: Updates, engine: (Installer) -> any UpdateEngine) {
        self.updates = updates
        super.init()
        sparkle = engine(self)
        watch = sparkle.onSession { [weak self] in self?.begin() }
    }

    func start(byItself: Bool) {
        do { try sparkle.start() } catch { return Self.log.error("cannot start: \(error)") }
        // Sparkle keeps this in the app's own settings.
        if !byItself { sparkle.automaticallyChecksForUpdates = false }
        if sparkle.automaticallyChecksForUpdates, !sparkle.sessionInProgress { sparkle.checkForUpdatesInBackground() }
    }

    var looksByItself: Bool {
        get { sparkle.automaticallyChecksForUpdates }
        set { sparkle.automaticallyChecksForUpdates = newValue }
    }

    /// Checks for what the person wants: now, or when Sparkle is free. A check of its own that runs already may answer before that.
    func begin() {
        guard updates.wish != .nothing else { return }
        do { try sparkle.start() } catch { return updates.ended(.trouble("Skill Studio cannot look for new versions. \(stays)")) }
        if !sparkle.sessionInProgress {
            cancelled = false
            sparkle.checkForUpdates()
        }
    }

    /// Between two parts there is nothing to end it with. Then the next part ends itself, as nobody wants it any more.
    func cancel() {
        cancelled = sparkle.sessionInProgress
        stop?()
        stop = nil
    }

    // The answers to Sparkle, each from what the person wants at that moment.

    func found(_ offer: Updates.Offer, isInstalling: Bool) -> SPUUserUpdateChoice {
        guard !cancelled else { return isInstalling ? .skip : .dismiss }
        (self.offer, stop) = (offer, nil)
        updates.found(offer)
        // One that waits for the end of the app was left by a run that broke off. Dismissed, it would get in when the app is quit.
        guard updates.wants(offer) else { return isInstalling ? .skip : .dismiss }
        if isInstalling { updates.isHere(offer) }
        return .install
    }

    /// Everything about it is checked by now. The press was for all of it, so nobody is asked again. Here `.skip` throws it away, and Sparkle offers it
    /// again; dismissed, it would get in when the app is quit.
    func ready() -> SPUUserUpdateChoice {
        guard !cancelled, let offer, updates.wants(offer) else { return .skip }
        updates.isHere(offer)
        return .install
    }

    func ended(_ error: (any Error)?) {
        let seen = offer
        (stop, offer) = (nil, nil)
        if cancelled { cancelled = false; return }
        // It was cancelled, or what it found was told. A press from after that is not answered yet, and gets a check of its own: `begin`.
        guard let error = error as NSError? else { return }
        // The last one of the chain says what it was; the first only at which step.
        var chain = [error]
        while let next = chain.last?.userInfo[NSUnderlyingErrorKey] as? NSError { chain.append(next) }
        Self.log.error("\(chain.map { "\($0.domain) \($0.code) \($0.localizedDescription)" }.joined(separator: ", because of "))")
        // Trouble with a version is no answer to who wants something else by now.
        if let seen, !updates.wants(seen) { return }
        updates.ended(end(chain))
    }
}

extension Installer: SPUUserDriver {
    /// Never asked, as Info.plist says that the app looks by itself.
    func show(_ request: SPUUpdatePermissionRequest) async -> SUUpdatePermissionResponse { .init(automaticUpdateChecks: true, sendSystemProfile: false) }

    func showUserInitiatedUpdateCheck(cancellation: @escaping () -> Void) {
        if cancelled || updates.wish == .nothing { cancellation() } else { stop = cancellation }
    }

    func showUpdateFound(with item: SUAppcastItem, state: SPUUserUpdateState) async -> SPUUserUpdateChoice {
        if item.isInformationOnlyUpdate {
            if !cancelled { updates.ended(.nothing("Skill Studio \(item.displayVersionString) has no download in the app. \(stays)")) }
            return .dismiss
        }
        return found(.init(version: item.displayVersionString, build: item.versionString), isInstalling: state.stage == .installing)
    }

    func showDownloadInitiated(cancellation: @escaping () -> Void) {
        guard !cancelled, let offer, updates.wants(offer) else { return cancellation() }
        (stop, size, here) = (cancellation, 0, 0)
    }
    func showDownloadDidReceiveExpectedContentLength(_ length: UInt64) { size = length }
    func showDownloadDidReceiveData(ofLength length: UInt64) {
        here += length
        if !cancelled, let offer { updates.loaded(size > 0 ? min(1, Double(here) / Double(size)) : nil, of: offer) }
    }
    func showDownloadDidStartExtractingUpdate() {
        stop = nil
        if !cancelled, let offer { updates.isHere(offer) }
    }

    func showReadyToInstallAndRelaunch() async -> SPUUserUpdateChoice { ready() }

    // All of these come to `Updates` with the end of the check.
    func showUpdateNotFoundWithError(_ error: any Error) async {}
    func showUpdaterError(_ error: any Error) async {}
    func dismissUpdateInstallation() { stop = nil }
    func showExtractionReceivedProgress(_ progress: Double) {}
    func showInstallingUpdate(withApplicationTerminated isGone: Bool, retryTerminatingApplication: @escaping () -> Void) {}
    func showUpdateInstalledAndRelaunched(_ isOpen: Bool) async {}
    func showUpdateReleaseNotes(with data: SPUDownloadData) {}
    func showUpdateReleaseNotesFailedToDownloadWithError(_ error: any Error) {}
}

extension Installer: SPUUpdaterDelegate {
    func updater(_ updater: SPUUpdater, didFinishUpdateCycleFor check: SPUUpdateCheck, error: (any Error)?) { ended(error) }

    private func end(_ chain: [NSError]) -> Updates.End {
        if let network = chain.last(where: { $0.domain == NSURLErrorDomain }) {
            switch network.code {
            case NSURLErrorNotConnectedToInternet: return .trouble("This Mac is not connected to the internet, so there is no telling whether there is a newer version.")
            case NSURLErrorTimedOut: return .trouble("GitHub did not answer in time. \(stays)")
            default: return .trouble("GitHub, where new versions come from, cannot be reached. \(stays)")
            }
        }
        let codes = chain.filter { $0.domain == SUSparkleErrorDomain }.map { SUError(rawValue: OSStatus($0.code)) }
        if [.appcastParseError, .appcastError, .resumeAppcastError].contains(codes.first ?? nil) {
            return .trouble("The list of new versions is damaged, or is not from the maker of Skill Studio. \(stays)")
        }
        // Each of these stands below an error that only says that the installing failed.
        if codes.contains(.downgradeError) { return .trouble("What was offered as a new version is an older one. \(stays)") }
        if codes.contains(where: { [.validationError, .signatureError, .unarchivingError].contains($0) }) {
            return .trouble("The new version is damaged, or is not from the maker of Skill Studio, so it was not installed. \(stays)")
        }
        switch codes.first ?? nil {
        case .noUpdateError:
            guard let why = chain[0].userInfo[SPUNoUpdateFoundReasonKey] as? OSStatus, SPUNoUpdateFoundReason(rawValue: why) == .systemIsTooOld else {
                return .nothing("Skill Studio \(updates.copy.version) is the newest version.")
            }
            let item = chain[0].userInfo[SPULatestAppcastItemFoundKey] as? SUAppcastItem
            return .nothing("Skill Studio \(item?.displayVersionString ?? "") needs macOS \(item?.minimumSystemVersion ?? "") or later. \(stays)")
        case .installationCanceledError, .installationAuthorizeLaterError: return .trouble("No administrator allowed it. \(stays)")
        case .authenticationFailure, .installationWriteNoPermissionError, .fileCopyFailure:
            return .trouble("macOS did not let the new version take the place of this one. \(stays)")
        case .downloadError, .temporaryDirectoryError: return .trouble("The new version could not be loaded. \(stays)")
        default: return .trouble("The new version was not installed. \(stays)")
        }
    }
}
