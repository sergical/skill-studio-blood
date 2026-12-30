import SwiftUI

struct MainWindow: View {
    let browser: Browser

    var body: some View {
        NavigationSplitView {
            Sidebar(browser: browser)
                .navigationSplitViewColumnWidth(min: 190, ideal: 210, max: 280)
        } content: {
            Group {
                if browser.shelf == .activity { ActivityColumn(browser: browser) } else { SkillListColumn(browser: browser) }
            }
            .navigationSplitViewColumnWidth(min: 260, ideal: 330, max: 460)
        } detail: {
            if browser.shelf == .activity {
                ActivityPage(browser: browser)
            } else if let id = browser.chosen, let skill = browser.library.skill(id) {
                SkillPage(skill: skill, library: browser.library) { browser.chosen = $0 }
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
        }
        // The system may tell this on any thread.
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged).receive(on: RunLoop.main)) { _ in
            if browser.shelf == .activity { Task { await browser.recount(again: true) } }
        }
        .onChange(of: browser.shelf == .activity) { _, isOpen in
            if isOpen { Task { await browser.recount() } }
        }
        .task {
            await browser.start()
            #if MEASURE
                await Measure.run(browser)
            #endif
        }
    }
}
