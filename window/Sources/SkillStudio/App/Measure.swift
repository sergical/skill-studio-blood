#if MEASURE
    import AppKit
    import SwiftUI

    /// Times the open window from inside, prints it and quits. Only `window/run.sh measure` builds this.
    @MainActor
    enum Measure {
        /// How long the main thread worked in each turn of its loop, in milliseconds. While it works, nothing is drawn.
        private static var turns: [Double] = []
        private static var woke = ContinuousClock.now

        static func run(_ browser: Browser) async {
            report("list read and shown", since: started())
            if CommandLine.arguments.contains("--theme") {
                // What the Mac does to an open app when its theme changes, for this app alone.
                for theme in [NSAppearance.Name.aqua, .darkAqua, .aqua] {
                    try? await Task.sleep(for: .seconds(1.5))
                    NSApp.appearance = NSAppearance(named: theme)
                }
                try? await Task.sleep(for: .seconds(3))
                return quit()
            }
            watchTurns()
            try? await Task.sleep(for: .seconds(1))
            browser.shelf = .all
            try? await Task.sleep(for: .milliseconds(300))
            report("scroll a whole list of \(browser.shown.count)", await scroll())
            var typed: [Double] = []
            for words in ["c", "co", "con", "cont", "con", "co", "c", "", "f", "fi", "fix", "fix l", "fix", "fi", "f", ""] {
                turns = []
                browser.filter = words
                try? await Task.sleep(for: .milliseconds(120))
                typed.append(turns.max() ?? 0)
            }
            report("each key in the filter", typed)
            await grid(browser)
            var steps: [Double] = []
            for _ in 0..<40 {
                turns = []
                browser.step(1)
                try? await Task.sleep(for: .milliseconds(60))
                steps.append(turns.max() ?? 0)
            }
            report("each arrow key, with its page", steps)
            let look = ContinuousClock.now
            await browser.library.look()
            print("ask the program and read \(browser.library.skills.count) skills: \((ContinuousClock.now - look) / .milliseconds(1)) ms")
            await activity(browser)
            await changes(browser)
            await home(browser)
            quit()
        }

        private static func grid(_ browser: Browser) async {
            func busy(_ wait: Int = 250, _ change: () -> Void) async -> Double {
                turns = []
                change()
                try? await Task.sleep(for: .milliseconds(wait))
                return turns.max() ?? 0
            }
            report("open the grid of \(browser.shown.count) skills by \(browser.library.agents.count) agents", [await busy(600) { browser.wantsGrid = true }])
            report("open it again", [await busy(600) { browser.wantsGrid = false }, await busy(600) { browser.wantsGrid = true }].suffix(1))
            report("scroll the grid", await scroll())
            var typed: [Double] = []
            for words in ["c", "co", "con", "cont", "con", "co", "c", "", "f", "fi", "fix", "fix l", "fix", "fi", "f", ""] { typed.append(await busy(120) { browser.filter = words }) }
            report("each key in the filter over the grid", typed)
            var steps: [Double] = []
            for _ in 0..<20 { steps.append(await busy(60) { browser.step(1) }) }
            for by in [1, 1, 1, -1, -1, -1] { steps.append(await busy(60) { browser.stepColumn(by) }) }
            report("each arrow key in the grid", steps)
            var other: [Double] = []
            for change in [{ browser.order = .uses }, { browser.filters.isUnused = true }, { browser.filters.agent = "codex" }, { browser.order = .name }, { browser.filters = Filters() }] { other.append(await busy(250, change)) }
            report("each filter and order in the grid", other)
            await comeBack(browser)
            browser.wantsGrid = false
            try? await Task.sleep(for: .milliseconds(300))
        }

        /// The person comes back from another app, with the grid scrolled down and sorted by uses: all is read again.
        private static func comeBack(_ browser: Browser) async {
            browser.order = .uses
            _ = await scroll()
            let list = scrollViews(NSApp.windows.first?.contentView).max(by: { height($0) < height($1) })
            let before = (browser.chosen, list?.contentView.bounds.origin)
            var (all, busy): ([Double], [Double]) = ([], [])
            for _ in 0..<3 {
                // Not again within three seconds.
                try? await Task.sleep(for: .milliseconds(3100))
                turns = []
                let start = ContinuousClock.now
                await browser.comeBack()
                all.append((ContinuousClock.now - start) / .milliseconds(1))
                try? await Task.sleep(for: .milliseconds(300))
                busy.append(turns.max() ?? 0)
            }
            print("come back to the grid: all read again in \(all.map { Int($0) }) ms, choice and rows in place: \(before == (browser.chosen, list?.contentView.bounds.origin))")
            report("come back to the grid", busy)
        }

        /// From the press in the sidebar until advice and problems are those of now.
        private static func home(_ browser: Browser) async {
            turns = []
            let start = ContinuousClock.now
            browser.shelf = .home
            await browser.home.read(counting: true)
            let read = (ContinuousClock.now - start) / .milliseconds(1)
            try? await Task.sleep(for: .milliseconds(150))
            print("Home: \(browser.home.needs.count) problems and \(browser.home.advice.count) advices read in \(read) ms, longest turn with drawing \(turns.max() ?? 0) ms")
        }

        /// The first count waits on the open screen, so its turn has all from the data to the drawn calendar.
        private static func activity(_ browser: Browser) async {
            let activity = browser.activity
            func busy(_ change: () async -> Void) async -> Double {
                turns = []
                await change()
                try? await Task.sleep(for: .milliseconds(150))
                return turns.max() ?? 0
            }
            browser.shelf = .activity
            let start = ContinuousClock.now
            let first = await busy { await activity.count() }
            print("Activity: \(activity.tally.found) uses of \(activity.tally.skills.count) skills counted, read and grouped in \((ContinuousClock.now - start) / .milliseconds(1) - 150) ms, longest turn with drawing \(first) ms")
            report("open Activity again", [await busy { browser.shelf = .all }, await busy { browser.shelf = .activity }].suffix(1))
            var days: [Double] = []
            for by in [-1, -1, -7, -7, 1, 1, 7, -1, -1, -1, -7, 1] { days.append(await busy { activity.step(by) }) }
            report("each arrow key in the calendar", days)
            var lenses: [Double] = []
            for agent in activity.heard { lenses.append(await busy { activity.lens.agent = agent.id }) }
            for kind in Uses.Kind.allCases { lenses.append(await busy { activity.lens = .init(kind: kind) }) }
            report("each filter", lenses)
            (activity.lens, activity.day, activity.showsAll) = (.init(), nil, true)
            try? await Task.sleep(for: .milliseconds(300))
            report("scroll all skills of 30 days", await scroll())
        }

        private static func changes(_ browser: Browser) async {
            func busy(_ change: () async -> Void) async -> Double {
                turns = []
                await change()
                try? await Task.sleep(for: .milliseconds(400))
                return turns.max() ?? 0
            }
            report("open Changes", [await busy { browser.shelf = .changes }])
            await takeBack(browser.history.changes.first { $0.next.first?.args.first == "undo" }, "the newest", browser)
            let start = ContinuousClock.now
            while browser.history.hasMore || browser.history.isResting { await browser.history.readMore(); try? await Task.sleep(for: .milliseconds(5)) }
            print("Changes: \(browser.history.changes.count) read in \((ContinuousClock.now - start) / .milliseconds(1)) ms")
            report("leave and open Changes again", [await busy { browser.shelf = .all }, await busy { browser.shelf = .changes }].suffix(1))
            var rows: [Double] = []
            for change in browser.history.changes.prefix(20) { rows.append(await busy { browser.change = change.id }) }
            report("each row, with the page of its skill", rows)
            report("scroll all changes", await scroll())
            await takeBack(browser.history.changes.last { $0.next.first?.args.first == "undo" }, "one of the oldest", browser)
        }

        private static func takeBack(_ change: Past?, _ which: String, _ browser: Browser) async {
            guard let change, let way = change.next.first else { return }
            let start = ContinuousClock.now
            browser.history.take(way, of: change)
            while browser.library.isBusy || browser.history.isResting { try? await Task.sleep(for: .milliseconds(5)) }
            print("take back \(which) until its row and its skill are new: \((ContinuousClock.now - start) / .milliseconds(1)) ms")
        }

        /// Not from inside a task: the app waits for what it started, and the task would be in its way.
        private static func quit() {
            NSApp.perform(#selector(NSApplication.terminate), with: nil, afterDelay: 0)
        }

        /// One step for each picture the screen asks for.
        private static func scroll() async -> [Double] {
            guard let list = scrollViews(NSApp.windows.first?.contentView).max(by: { height($0) < height($1) }) else { return [] }
            let ticker = Ticker(list: list)
            turns = []
            await ticker.finish()
            let gaps = ticker.gaps.sorted()
            guard let longest = gaps.last else { return [] }
            print("scroll: \(gaps.count) pictures, time between two: half \(gaps[gaps.count / 2]) ms, 99 of 100 under \(gaps[gaps.count * 99 / 100]) ms, longest \(longest) ms")
            return turns
        }

        private static func height(_ view: NSScrollView) -> CGFloat { view.documentView?.frame.height ?? 0 }

        private static func scrollViews(_ view: NSView?) -> [NSScrollView] {
            guard let view else { return [] }
            return ((view as? NSScrollView).map { [$0] } ?? []) + view.subviews.flatMap(scrollViews)
        }

        private static func watchTurns() {
            let observer = CFRunLoopObserverCreateWithHandler(nil, CFRunLoopActivity.afterWaiting.rawValue | CFRunLoopActivity.beforeWaiting.rawValue, true, .max) { _, what in
                MainActor.assumeIsolated {
                    if what == .afterWaiting { woke = .now } else { turns.append((ContinuousClock.now - woke) / .milliseconds(1)) }
                }
            }
            CFRunLoopAddObserver(CFRunLoopGetMain(), observer, .commonModes)
        }

        private static func started() -> Date {
            var info = kinfo_proc()
            var size = MemoryLayout<kinfo_proc>.stride
            var name = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
            sysctl(&name, 4, &info, &size, nil, 0)
            let time = info.kp_proc.p_un.__p_starttime
            return Date(timeIntervalSince1970: Double(time.tv_sec) + Double(time.tv_usec) / 1e6)
        }

        private static func report(_ what: String, since: Date) {
            print("\(what): \(Int(Date.now.timeIntervalSince(since) * 1000)) ms after the start")
        }

        private static func report(_ what: String, _ times: [Double]) {
            let sorted = times.sorted()
            guard let last = sorted.last else { return print("\(what): nothing measured") }
            print("\(what): main thread busy, half under \(sorted[sorted.count / 2]) ms, 99 of 100 under \(sorted[sorted.count * 99 / 100]) ms, longest \(last) ms (\(times.count))")
        }

        static func windowDrawn() { report("first window drawn", since: started()) }
    }

    private final class Ticker: NSObject {
        let list: NSScrollView
        var gaps: [Double] = []
        private var last: CFTimeInterval?
        private var link: CADisplayLink?
        private var done: CheckedContinuation<Void, Never>?

        init(list: NSScrollView) { self.list = list }

        func finish() async {
            await withCheckedContinuation { done in
                self.done = done
                link = list.displayLink(target: self, selector: #selector(tick))
                link?.add(to: .main, forMode: .common)
            }
        }

        @objc private func tick(_ link: CADisplayLink) {
            if let last { gaps.append((link.timestamp - last) * 1000) }
            last = link.timestamp
            let clip = list.contentView
            let end = (list.documentView?.frame.height ?? 0) - clip.bounds.height
            guard clip.bounds.origin.y < end else {
                link.invalidate()
                done?.resume()
                return
            }
            clip.scroll(to: NSPoint(x: 0, y: min(clip.bounds.origin.y + 60, end)))
            list.reflectScrolledClipView(clip)
        }
    }
#endif
