import Foundation
import Testing

@testable import SkillStudio

/// The changes of the past, against the real program on a made-up home.
extension LibraryTests {
    private func row(_ browser: Browser, _ asked: String) throws -> Past { try #require(browser.history.changes.first { $0.asked == asked }) }

    @Test func `each past change has the program's own way back or its reason, and what a press does is there at once and once`() async throws {
        let browser = Browser(library: library)
        browser.shelf = .changes
        await browser.start()
        let before = browser.history.changes.count
        let codex = try place("api-docs", "codex")
        library.press(.off, at: codex)
        try await settle()
        // Somebody else, in a terminal.
        let other = try place("audit-forms", nil)
        _ = try await program.take(["remove", "audit-fonts"])
        let first = try await program.set(other.skill, to: .off, for: nil)
        _ = try await program.set(other.skill, to: .ask, for: nil)
        await library.look()
        await browser.reread()

        #expect(browser.history.changes.count == before + 4)
        let words = browser.history.changes.prefix(4).map { $0.words(library.name) }
        #expect(words == [
            .init(title: "Set to only when I ask", skills: ["audit-forms"]), .init(title: "Turned off", skills: ["audit-forms"]),
            .init(title: "Removed", skills: ["audit-fonts"]), .init(title: "Turned off", skills: ["api-docs"]),
        ])
        // A later change is about the same skill, so there is a reason and no button.
        let held = try #require(browser.history.changes.first { $0.id == first.undo })
        #expect(held.next.isEmpty)
        #expect(held.why?.contains("a later change is about the same") == true)

        // An older one, pressed twice. The skill is there again, and the ones after it stay.
        #expect(!library.skills.contains { $0.name == "audit-fonts" })
        let removed = try row(browser, "remove audit-fonts")
        browser.history.take(removed.next[0], of: removed)
        browser.history.take(removed.next[0], of: removed)
        try await settle()
        #expect(library.skills.contains { $0.name == "audit-fonts" })
        #expect(library.skill(other.skill)?.all.state == .ask)
        // Not by its old button either, before the history was read again.
        browser.history.take(removed.next[0], of: removed)
        #expect(!library.isBusy)
        #expect(try String(contentsOf: home.appending(path: "standin/runs"), encoding: .utf8).split(separator: "\n").count { $0 == "undo" } == 1)
        await browser.reread()
        #expect(try row(browser, "remove audit-fonts").state == .takenBack)

        // The one made at a switch goes back there with Shift+Cmd+Z.
        let off = try row(browser, "set api-docs off --agent codex")
        browser.history.take(off.next[0], of: off)
        try await settle()
        #expect(state(codex) == .automatic)
        browser.redo()
        try await settle()
        #expect(state(codex) == .off)
        #expect(browser.chosen == codex.skill)
    }

    @Test func `an unfinished change is told apart with its ways out, and one that is refused says so and changes nothing`() async throws {
        await library.look()
        let claude = try place("api-docs", "claude")
        let made = try #require(try await program.set(claude.skill, to: .off, for: "claude").undo)
        // Stopped at its very end, and then the person wrote in the same line.
        let changes = home.appending(path: ".agents/skill-studio-blood/changes")
        let files = FileManager.default
        try files.moveItem(at: changes.appending(path: "\(made)/turn.0.kept"), to: changes.appending(path: "\(made)/turn.0"))
        try files.moveItem(at: changes.appending(path: made), to: changes.appending(path: "\(made).making"))
        let settings = home.appending(path: ".claude/settings.json")
        let now = try String(contentsOf: settings, encoding: .utf8)
        try now.replacing("\"off\"", with: "\"name-only\"").write(to: settings, atomically: true, encoding: .utf8)
        let edited = try Data(contentsOf: settings)

        let browser = Browser(library: library)
        await browser.start()
        browser.shelf = .changes
        let open = try #require(browser.history.unfinished.first)
        #expect(open.id == made && browser.change == made)
        #expect(open.why?.contains("~/.claude/settings.json") == true)
        #expect(open.next.map { $0.args } == [["undo", made, "--let-go"]])

        // What the row still offers is refused when something came in between.
        browser.history.take(.init(say: "Take it back", args: ["undo", made]), of: open)
        try await settle()
        #expect(library.complaints[.change(made)]?.said.contains("~/.claude/settings.json") == true)
        #expect(try Data(contentsOf: settings) == edited)

        await browser.reread()
        browser.history.take(open.next[0], of: open)
        try await settle()
        await browser.reread()
        #expect(browser.history.unfinished.isEmpty)
        #expect(browser.history.changes.first { $0.id == made }?.state == .letGo)
        #expect(try Data(contentsOf: settings) == edited)
    }
}
