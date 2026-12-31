import Foundation
import Sparkle
import Testing

@testable import SkillStudio

/// What the person wants while Sparkle works, against a stand-in that calls in the order of Sparkle's source. The real one is in `checks/update.py`.
struct UpdateTests {
    /// Sparkle's `SPUUpdater`: busy from the start of a check to its end, and then again while it sets its clock. Each test says when the next thing happens.
    final class StandIn: UpdateEngine {
        unowned let installer: Installer
        var automaticallyChecksForUpdates = true
        private(set) var sessionInProgress = false { didSet { tell() } }
        /// The checks that a press started. One that is asked for while it is busy is lost, as with Sparkle.
        private(set) var checks = 0
        private(set) var wasCancelled = false
        private var tell: () -> Void = {}

        init(_ installer: Installer) { self.installer = installer }
        func start() {}
        func checkForUpdatesInBackground() { sessionInProgress = true }
        func checkForUpdates() { if !sessionInProgress { (sessionInProgress, wasCancelled, checks) = (true, false, checks + 1) } }
        func onSession(_ call: @escaping @MainActor @Sendable () -> Void) -> NSKeyValueObservation? {
            tell = { Task { call() } }
            return nil
        }

        func asksForList() { installer.showUserInitiatedUpdateCheck { self.wasCancelled = true } }
        func finds(_ offer: Updates.Offer) -> SPUUserUpdateChoice { installer.found(offer, isInstalling: false) }
        func loads() { installer.showDownloadInitiated { self.wasCancelled = true } }
        func unpacks() { installer.showDownloadDidStartExtractingUpdate() }
        /// The end of a check, and then the clock, which takes Sparkle a moment.
        func ends(_ error: SUError? = nil) {
            sessionInProgress = false
            installer.ended(error.map { NSError(domain: SUSparkleErrorDomain, code: Int($0.rawValue)) })
            if !sessionInProgress { sessionInProgress = true }
        }
        func hasSetClock() async {
            sessionInProgress = false
            for _ in 0..<5 { await Task.yield() }
        }
    }

    let updates: Updates
    let sparkle: StandIn
    let one = Updates.Offer(version: "0.9.1", build: "9001"), two = Updates.Offer(version: "0.9.2", build: "9002")

    init() {
        var copy = Copy(of: .main)
        (copy.place, copy.version) = (.ours, "0.9.0")
        var made: StandIn?
        updates = Updates(copy: copy, isOffered: true) { made = StandIn($0); return made! }
        sparkle = made!
    }

    /// The app has looked at its start, found 0.9.1, and shows it.
    private func shown() async {
        sparkle.checkForUpdatesInBackground()
        #expect(sparkle.finds(one) == .dismiss)
        sparkle.ends()
        await sparkle.hasSetClock()
        #expect(updates.stage == .found(one, cameBetween: false))
    }

    @Test func `one press installs the version that the line shows`() async {
        await shown()
        updates.update(one)
        sparkle.asksForList()
        #expect(sparkle.finds(one) == .install)
        sparkle.loads()
        sparkle.unpacks()
        #expect(sparkle.installer.ready() == .install)
        #expect(updates.stage == .installing(one))
        #expect(!sparkle.wasCancelled)
    }

    @Test func `a version that came after the press is not installed, but offered, also when only its build is another`() async {
        await shown()
        var shownOffer = one
        for next in [two, Updates.Offer(version: "0.9.2", build: "9003")] {
            updates.update(shownOffer)
            #expect(sparkle.finds(next) == .dismiss)
            #expect(updates.stage == .found(next, cameBetween: true))
            shownOffer = next
            sparkle.ends()
            await sparkle.hasSetClock()
        }
        #expect(sparkle.checks == 2)
        updates.update(shownOffer)
        #expect(sparkle.finds(.init(version: "0.9.2", build: "9003")) == .install)
    }

    @Test func `Cancel before the loading begins ends it as soon as it begins, and nothing is installed`() async {
        await shown()
        updates.update(one)
        #expect(sparkle.finds(one) == .install)
        updates.cancel()
        #expect(!sparkle.wasCancelled)
        sparkle.loads()
        #expect(sparkle.wasCancelled)
        // It was here already, so there was nothing to load and nothing to cancel.
        sparkle.unpacks()
        #expect(sparkle.installer.ready() == .skip)
        #expect(updates.stage == .found(one, cameBetween: false))
        sparkle.ends()
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 1)
    }

    @Test func `a press while Sparkle sets its clock is kept, and starts when that is done`() async {
        sparkle.checkForUpdatesInBackground()
        sparkle.ends(.noUpdateError)
        updates.look()
        #expect(sparkle.checks == 0)
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 1)
        sparkle.asksForList()
        sparkle.ends(.noUpdateError)
        #expect(updates.stage == .nothing("Skill Studio 0.9.0 is the newest version."))
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 1)
    }

    @Test func `a press right after Cancel gets a check of its own, and not the end of the cancelled one`() async {
        updates.look()
        sparkle.asksForList()
        updates.cancel()
        #expect(sparkle.wasCancelled)
        updates.look()
        sparkle.ends()
        #expect(updates.stage == .looking)
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 2)
        #expect(sparkle.finds(one) == .dismiss)
        #expect(updates.stage == .found(one, cameBetween: false))
        sparkle.ends()
        await sparkle.hasSetClock()

        // Cancel a download, then immediately ask for that same build before the old download reports its error.
        updates.update(one)
        #expect(sparkle.finds(one) == .install)
        sparkle.loads()
        updates.cancel()
        #expect(sparkle.wasCancelled)
        updates.update(one)
        sparkle.ends(.downloadError)
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 4)
        #expect(sparkle.finds(one) == .install)
        sparkle.loads()
        #expect(sparkle.installer.ready() == .install)
        #expect(updates.stage == .installing(one))
    }

    @Test func `a press while the app looks by itself is answered by that check, and the next one installs`() async {
        sparkle.checkForUpdatesInBackground()
        updates.look()
        #expect(sparkle.finds(one) == .dismiss)
        #expect(updates.stage == .found(one, cameBetween: false))
        // Pressed before that check is over.
        updates.update(one)
        sparkle.ends()
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 1)
        #expect(sparkle.finds(one) == .install)
    }

    @Test func `a version that fails after it was found says so, and is wanted no more`() async {
        await shown()
        updates.update(one)
        #expect(sparkle.finds(one) == .install)
        sparkle.loads()
        sparkle.ends(.downloadError)
        #expect(updates.stage == .failed("The new version could not be loaded. Skill Studio 0.9.0 stays as it is."))
        await sparkle.hasSetClock()
        #expect(sparkle.checks == 1)
        // The next check of the app's own offers it, and installs nothing.
        sparkle.checkForUpdatesInBackground()
        #expect(sparkle.finds(one) == .dismiss)
        #expect(updates.stage == .found(one, cameBetween: false))
    }
}
