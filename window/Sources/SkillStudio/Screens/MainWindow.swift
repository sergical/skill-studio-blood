import SwiftUI

struct MainWindow: View {
    let browser: Browser

    var body: some View {
        NavigationSplitView {
            Sidebar(browser: browser)
                .navigationSplitViewColumnWidth(min: 190, ideal: 210, max: 280)
        } content: {
            Group {
                switch browser.shelf {
                case .activity: ActivityColumn(browser: browser)
                case .changes: ChangesColumn(browser: browser)
                default: SkillListColumn(browser: browser)
                }
            }
            .navigationSplitViewColumnWidth(min: 260, ideal: 330, max: 460)
        } detail: {
            if browser.shelf == .activity {
                ActivityPage(browser: browser)
            } else if let id = browser.chosen, let skill = browser.library.skill(id) {
                SkillPage(skill: skill, library: browser.library, open: { browser.chosen = $0 }, copy: browser.copy)
            } else if browser.shelf == .changes, browser.change != nil {
                ContentUnavailableView("No page for this change", systemImage: "clock.arrow.circlepath", description: Text("It was about no skill, or about one that is not here now.")).background(Color("Page"))
            } else if browser.library.hasList {
                ContentUnavailableView("No skill chosen", systemImage: "square.stack.3d.up").background(Color("Page"))
            } else {
                Color("Page").ignoresSafeArea()
            }
        }
        .toolbarBackgroundVisibility(.hidden, for: .windowToolbar)
        .frame(minWidth: 860, minHeight: 480)
        // Nobody hears of a change while the Mac sleeps.
        .onReceive(NSWorkspace.shared.notificationCenter.publisher(for: NSWorkspace.didWakeNotification)) { _ in
            Task { await browser.library.look() }
        }
        // New uses are made in another window, so they are counted when the person comes back from it.
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await browser.recount() }
            if browser.shelf == .changes { Task { await browser.reread() } }
        }
        // Every change of this window is one more. A look comes after a change that somebody else made.
        .onChange(of: browser.library.changes) { Task { await browser.reread() } }
        .onChange(of: browser.library.read) { if browser.shelf == .changes { Task { await browser.reread() } } }
        // The system may tell this on any thread.
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged).receive(on: RunLoop.main)) { _ in
            if browser.shelf == .activity { Task { await browser.recount(again: true) } }
        }
        .onChange(of: browser.shelf == .activity) { _, isOpen in
            if isOpen { Task { await browser.recount() } }
        }
        .onChange(of: browser.shelf == .changes) { _, isOpen in
            if isOpen { Task { await browser.reread() } }
        }
        .task {
            await browser.start()
            #if MEASURE
                await Measure.run(browser)
            #endif
        }
    }
}
