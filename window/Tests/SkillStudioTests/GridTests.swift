import Foundation
import Testing

@testable import SkillStudio

/// The filters, the order and the grid of the window against `list` of the program.
extension LibraryTests {
    @Test func `each filter leaves the skills that list leaves for it, and the order is the one of list`() async throws {
        try await addNeeds()
        // From inside a repo, so that skills of it are here too.
        var there = program
        there.folder = home.appending(path: "src/shop").path
        let browser = Browser(library: Library(program: there))
        await browser.start()
        browser.shelf = .all
        func list(_ options: [String]) async throws -> [Skill.ID] {
            let answer = try await answer(["list"] + options, in: there.folder)
            return try #require((answer["data"] as? [String: Any])?["skills"] as? [[String: Any]]).compactMap { $0["id"] as? String }
        }
        func shown(_ filters: Filters) -> [Skill.ID] {
            browser.filters = filters
            return browser.shown.map(\.id)
        }
        let cases: [(Filters, [String])] = [
            (Filters(words: "audit"), ["audit"]),
            (Filters(want: .off), ["--state", "off"]),
            (Filters(want: .ask, agent: "codex"), ["--state", "ask", "--agent", "codex"]),
            (Filters(source: .named("acme/writing")), ["--source", "acme/writing"]),
            (Filters(source: .byHand), ["--source", "by-hand"]),
            (Filters(folder: .repo(there.folder)), ["--here"]),
            (Filters(isUnused: true), ["--not-used"]),
        ]
        for (filters, options) in cases {
            let ids = try await list(options)
            #expect(!ids.isEmpty && shown(filters) == ids, "\(options)")
        }

        let faulty = try await list(["--problems"])
        #expect(!faulty.isEmpty)
        browser.filters = Filters(hasProblem: true)
        for _ in 0..<500 where browser.problems == nil { try await Task.sleep(for: .milliseconds(10)) }
        #expect(browser.shown.map(\.id) == faulty)
        #expect(shown(Filters(words: "pdf", want: .off, isUnused: true)).isEmpty)

        browser.filters = Filters()
        browser.order = .uses
        #expect(try await browser.shown.map(\.id) == list(["--sort", "uses"]))
        browser.order = .lastUse
        let used = browser.shown.map { $0.record?.used }
        let days = used.compactMap { $0?.last }
        #expect(!days.isEmpty && days == days.sorted(by: >) && used.prefix(days.count).allSatisfy { $0?.last != nil })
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

        (browser.chosen, browser.column) = (browser.shown.last?.id, "claude")
        browser.undo()
        try await settle()
        #expect(try Data(contentsOf: settings) == before)
        #expect(browser.showsGrid && browser.target?.place == pdf)
    }
}
