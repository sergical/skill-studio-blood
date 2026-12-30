import Foundation
import Testing

@testable import SkillStudio

/// The filters, the order and the grid of the window against `list` of the program.
extension LibraryTests {
    /// What the window makes of the one list it has is what the program answers to the same question: any mix of filters, by any agent, in either order, with the same number beside each name.
    @Test func `every mix of filters leaves the skills and the uses that list has for it`() async throws {
        try await addNeeds()
        _ = try await program.set(try #require(try await program.list().content.skills.first { $0.name == "pdf" }).id, to: .off, for: "codex")
        // From inside a repo, so that skills of it are here too.
        var there = program
        there.folder = home.appending(path: "src/shop").path
        let browser = Browser(library: Library(program: there))
        await browser.start()
        browser.shelf = .all
        browser.filters = Filters(hasProblem: true)
        try await wait { browser.problems != nil }

        var (dice, seen) = (Dice(state: 28), 0)
        for _ in 0..<16 {
            var (filters, flags) = (Filters(), [String]())
            func maybe(_ change: () -> Void) { if dice.next() % 3 == 0 { change() } }
            maybe { filters.words = ["audit", "notes", "pdf"].randomElement(using: &dice)!; flags += [filters.words] }
            maybe { filters.want = [.automatic, .ask, .off].randomElement(using: &dice)!; flags += ["--state", filters.want!.rawValue] }
            if dice.next() % 3 != 0 { filters.agent = browser.library.agents.randomElement(using: &dice)!.id; flags += ["--agent", filters.agent!] }
            maybe { filters.source = Bool.random(using: &dice) ? .byHand : .named("acme/writing"); flags += ["--source", filters.source == .byHand ? "by-hand" : "acme/writing"] }
            maybe { filters.folder = .repo(there.folder); flags += ["--here"] }
            maybe { filters.isUnused = true; flags += ["--not-used"] }
            maybe { filters.hasProblem = true; flags += ["--problems"] }
            browser.order = Bool.random(using: &dice) ? .uses : .name
            if browser.order == .uses { flags += ["--sort", "uses"] }
            browser.filters = filters

            let rows = try #require((try await answer(["list"] + flags, in: there.folder)["data"] as? [String: Any])?["skills"] as? [[String: Any]])
            let told = rows.map { row in "\(row["id"]!) \(((row["record"] as? [String: Any])?["used"] as? [String: Any])?["sessions"] ?? "not known")" }
            // Without a state `list --agent` leaves out what the agent has off, which the window shows as its shelf does.
            let shown = browser.shown.filter { skill in filters.want != nil || filters.agent == nil || skill.each.contains { $0.agent == filters.agent && $0.state != .off } }
            #expect(shown.map { "\($0.id) \($0.record?.used(by: filters.agent).map { "\($0.sessions)" } ?? "not known")" } == told, "\(flags)")
            seen += told.count
        }
        #expect(seen > 0)

        browser.filters = Filters(agent: "codex")
        browser.order = .lastUse
        let used = browser.shown.map { $0.record?.used(by: "codex") }
        let days = used.compactMap { $0?.last }
        #expect(!days.isEmpty && days == days.sorted(by: >) && used.prefix(days.count).allSatisfy { $0?.last != nil })

        // A question that fails takes nothing away, and is told.
        browser.filters = Filters(hasProblem: true)
        let known = browser.problems
        try steer("fault", "crash")
        await browser.askProblems()
        #expect(browser.problems == known && browser.problemTrouble == .crashed)
    }

    private struct Dice: RandomNumberGenerator {
        var state: UInt64
        mutating func next() -> UInt64 {
            state = state &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
            return state >> 16 | state << 48
        }
    }

    private func wait(_ isSo: () throws -> Bool) async throws {
        for _ in 0..<6000 where try !isSo() { try await Task.sleep(for: .milliseconds(10)) }
        #expect(try isSo())
    }

    /// Skills are used and edited in other apps, and macOS does not tell of every edit: here of none.
    @Test func `who comes back to the skills finds the uses and the files of now, and the choice stays`() async throws {
        try await addNeeds()
        try steer("fault", "unwatched")
        let browser = Browser(library: library)
        await browser.start()
        (browser.shelf, browser.wantsGrid, browser.order) = (.all, true, .uses)
        func uses() -> Int? { library.skills.first { $0.name == "pdf" }?.record?.used(by: "claude")?.sessions }
        try await wait { !browser.activity.isCounting && !library.isLooking && uses() != nil }
        let (chosen, before) = (try place("api-docs", nil).skill, try #require(uses()))
        browser.chosen = chosen

        try use("pdf", in: "one")
        try write(".agents/skills/pdf/SKILL.md", "---\nname: pdf\ndescription: Edited meanwhile.\n---\n")
        await browser.comeBack()
        #expect(uses() == before + 1 && browser.chosen == chosen)
        #expect(library.skills.contains { $0.about == "Edited meanwhile." })
        // Going to and fro asks for nothing more.
        let ran = try runs()
        await browser.comeBack()
        #expect(try runs() == ran)

        // While the window stays in front: the shelf, the order and the filter each ask for a count of now.
        let ways: [() -> Void] = [{ browser.shelf = .changes; browser.shelf = .all }, { browser.order = .name; browser.order = .lastUse }, { browser.filters.isUnused = true }]
        for (n, way) in ways.enumerated() {
            try use("pdf", in: "more\(n)")
            way()
            try await wait { uses() == before + 2 + n }
        }
    }

    @Test func `a cell of the grid makes the change of set for that agent, and Undo goes back to the cell`() async throws {
        let settings = home.appending(path: ".codex/config.toml")
        let before = try Data(contentsOf: settings)
        let browser = Browser(library: library)
        await browser.start()
        let pdf = try place("pdf", "codex")
        let done = try await program.set(pdf.skill, to: .off, for: "codex")
        let after = try Data(contentsOf: settings)
        _ = try await program.take(["undo", #require(done.undo)])
        #expect(try Data(contentsOf: settings) == before && after != before)
        await library.look()

        (browser.shelf, browser.wantsGrid) = (.all, true)
        (browser.chosen, browser.column) = (pdf.skill, "claude")
        browser.stepColumn(1)
        #expect(browser.column == "codex" && browser.target?.place == pdf)
        browser.press(.off)
        try await settle()
        #expect(try Data(contentsOf: settings) == after)
        #expect(state(pdf) == .off && library.newest == pdf)
        #expect(library.skill(pdf.skill)?.record != nil)

        // A key changes nothing that is out of sight, and Undo brings what it takes back in sight.
        for filters in [Filters(words: "bug-report"), Filters(want: .off)] {
            if state(pdf) != .off {
                browser.press(.off)
                try await settle()
            }
            (browser.filters, browser.column) = (filters, "claude")
            browser.undo()
            try await settle()
            #expect(try Data(contentsOf: settings) == before)
            #expect(browser.showsGrid && browser.target?.place == pdf && browser.canPress(.off))
            #expect(browser.shown.contains { $0.id == pdf.skill })
        }
        browser.filters = Filters(words: "pdf", want: .automatic, agent: "codex")
        (browser.chosen, browser.column) = (pdf.skill, "codex")
        browser.press(.off)
        try await settle()
        #expect(state(pdf) == .off && !browser.shown.contains { $0.id == pdf.skill } && !browser.canPress(.automatic))
    }
}
