import Foundation
import Sparkle
import os

/// Sparkle, which finds, loads, checks and installs a new version, without its own windows: `Updates` holds what is shown.
final class Installer: NSObject {
    private unowned let updates: Updates
    private var sparkle: SPUUpdater!
    private var stop: (() -> Void)?
    /// Whether the person ended the check that runs, and Sparkle has not said yet that it is over.
    private var isStopped = false
    private var (size, here) = (UInt64(0), UInt64(0))
    private static let log = Logger(subsystem: "dev.skill-studio.window", category: "update")

    init(bundle: Bundle, updates: Updates) {
        self.updates = updates
        super.init()
        sparkle = SPUUpdater(hostBundle: bundle, applicationBundle: bundle, userDriver: self, delegate: self)
    }

    func start(byItself: Bool) {
        do { try sparkle.start() } catch { return Self.log.error("cannot start: \(error)") }
        // Sparkle keeps this in the app's own settings.
        if !byItself { sparkle.automaticallyChecksForUpdates = false }
        if sparkle.automaticallyChecksForUpdates, !sparkle.sessionInProgress { sparkle.checkForUpdatesInBackground() }
    }

    /// When a check of its own runs already, that one answers.
    func look() { if !sparkle.sessionInProgress { sparkle.checkForUpdates() } }

    func cancel() {
        guard let stop else { return }
        (self.stop, isStopped) = (nil, true)
        stop()
    }
}

extension Installer: SPUUserDriver {
    /// Never asked, as Info.plist says that the app looks by itself.
    func show(_ request: SPUUpdatePermissionRequest) async -> SUUpdatePermissionResponse { .init(automaticUpdateChecks: true, sendSystemProfile: false) }

    func showUserInitiatedUpdateCheck(cancellation: @escaping () -> Void) { stop = cancellation }

    func showUpdateFound(with item: SUAppcastItem, state: SPUUserUpdateState) async -> SPUUserUpdateChoice {
        stop = nil
        return updates.found(item.displayVersionString) ? .install : .dismiss
    }

    func showDownloadInitiated(cancellation: @escaping () -> Void) { (stop, size, here) = (cancellation, 0, 0) }
    func showDownloadDidReceiveExpectedContentLength(_ length: UInt64) { size = length }
    func showDownloadDidReceiveData(ofLength length: UInt64) {
        here += length
        updates.loaded(size > 0 ? min(1, Double(here) / Double(size)) : nil)
    }
    func showDownloadDidStartExtractingUpdate() {
        stop = nil
        updates.isHere()
    }

    /// Everything about it is checked by now. The press was for all of it, so nobody is asked again.
    func showReadyToInstallAndRelaunch() async -> SPUUserUpdateChoice { .install }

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
    func updater(_ updater: SPUUpdater, didFinishUpdateCycleFor check: SPUUpdateCheck, error: (any Error)?) {
        stop = nil
        if isStopped {
            isStopped = false
            // The person pressed again before it was over.
            if updates.isAsked { sparkle.checkForUpdates() }
            return
        }
        guard let error = error as NSError? else { return updates.ended(.told) }
        // The last one of the chain says what it was; the first only at which step.
        var chain = [error]
        while let next = chain.last?.userInfo[NSUnderlyingErrorKey] as? NSError { chain.append(next) }
        Self.log.error("\(chain.map { "\($0.domain) \($0.code) \($0.localizedDescription)" }.joined(separator: ", because of "))")
        updates.ended(end(chain))
    }

    private func end(_ chain: [NSError]) -> Updates.End {
        let stays = "Skill Studio \(updates.copy.version) stays as it is."
        if let network = chain.last(where: { $0.domain == NSURLErrorDomain }) {
            switch network.code {
            case NSURLErrorCancelled: return .told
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
