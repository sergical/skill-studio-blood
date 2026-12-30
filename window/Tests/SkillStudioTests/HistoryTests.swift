import Foundation
import Testing

@testable import SkillStudio

/// The changes of the past, against the real program on a made-up home.
extension LibraryTests {
    private func row(_ browser: Browser, _ asked: String) throws -> Past { try #require(browser.history.changes.first { $0.asked == asked }) }

    /// Reads the history until its rows are those of now, as the window does after each look. macOS may tell late of what a test wrote.
    private func rested(_ browser: Browser) async throws {
        repeat { await browser.reread() } while browser.history.isResting && browser.history.trouble == nil
    }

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
        #expect(try runs("undo") == 1)
        await browser.reread()
        #expect(try row(browser, "remove audit-fonts").state == .takenBack)

        // The one made at a switch is made again there with Shift+Cmd+Z, and Show goes to it.
        let off = try row(browser, "set api-docs off --agent codex")
        browser.history.take(off.next[0], of: off)
        try await settle()
        #expect(state(codex) == .automatic)
        browser.redo()
        try await settle()
        #expect(state(codex) == .off)
        browser.showUnseen()
        #expect(browser.chosen == codex.skill)
    }

    @Test func `a change is made again alone, and not the one that a terminal took back since`() async throws {
        let browser = Browser(library: library)
        // Not on a shelf with skills: it counts and looks in the background, and the rows here rest after that until the window has read them again.
        browser.shelf = .activity
        await browser.start()
        let codex = try place("api-docs", "codex")
        library.press(.off, at: codex)
        library.undo()
        try await settle()
        await browser.reread()
        let row = try row(browser, "set api-docs off --agent codex")
        let again = try #require(row.next.first { $0.args == ["redo", row.id] })
        let other = try place("pdf", "codex")
        let made = try #require(try await program.set(other.skill, to: .off, for: "codex").undo)
        _ = try await program.take(["undo", made])
        // Before the window heard of it: then its button rests.
        library.take(again, of: row)
        try await settle()
        #expect(library.complaints[.change(row.id)]?.said.contains("a change was made or taken back since") == true)
        await library.look()
        #expect(state(codex) == .automatic)
        #expect(state(other) == .automatic)
    }

    @Test func `beside the chosen row is the page of its skill, and an agent that is shown again is there at once`() async throws {
        await library.look()
        let (docs, notes) = (try place("api-docs", nil).skill, try place("changelog", nil).skill)
        _ = try await program.set(notes, to: .off, for: nil)
        _ = try await program.set(docs, to: .off, for: nil)
        _ = try await program.take(["agents", "hide", "pi"])
        let browser = Browser(library: library)
        browser.shelf = .activity
        await browser.start()
        #expect(!library.agents.contains { $0.id == "pi" })
        browser.shelf = .changes
        browser.change = try row(browser, "set changelog off").id
        #expect(browser.chosen == notes)
        browser.shelf = .activity
        browser.chosen = docs
        browser.shelf = .changes
        #expect(browser.chosen == notes)
        // Another skill, from a link on the page.
        browser.open(docs)
        #expect(browser.chosen == docs && browser.change == nil)

        let hidden = try row(browser, "agents hide pi")
        #expect(hidden.words(library.name).title == "Hid pi")
        browser.history.take(hidden.next[0], of: hidden)
        try await settle()
        #expect(library.agents.contains { $0.id == "pi" })
    }

    @Test func `a change that is made again only in part is in effect, and the next Undo takes it back`() async throws {
        // This repo has a skill of the same name, which pi loads there.
        try write("shop/.agents/skills/api-docs/SKILL.md", "---\nname: api-docs\ndescription: The shop's own.\n---\n")
        try FileManager.default.createDirectory(at: home.appending(path: "shop/.git"), withIntermediateDirectories: true)
        let shop = home.appending(path: "shop").path
        try write(".pi/agent/trust.json", "{\"\(shop)\": true}")
        await library.look()
        let made = try #require(try await program.set(try place("api-docs", "pi").skill, to: .off, for: "pi").undo)
        var there = program
        there.folder = shop
        let library = Library(program: there)
        let browser = Browser(library: library)
        browser.shelf = .activity
        await browser.start()
        await browser.reread()
        let row = try #require(browser.history.changes.first { $0.id == made })
        browser.history.take(row.next[0], of: row)
        try await settle(library)
        #expect(library.canRedo && !library.canUndo)
        library.redo()
        try await settle(library)
        #expect(library.complaints[.change(made)]?.left.map(\.agent) == ["pi"])
        #expect(library.canUndo && !library.canRedo)
        await browser.reread()
        #expect(browser.history.offersUndo(of: made))
        library.undo()
        try await settle(library)
        #expect(library.canRedo && !library.canUndo)
        await browser.reread()
        #expect(!browser.history.offersUndo(of: made))
    }

    @Test func `the older changes come also when the person reaches the last row while the rows are read again`() async throws {
        await library.look()
        for want in [Want.off, .ask, .off] { _ = try await program.set(try place("api-docs", "codex").skill, to: want, for: "codex") }
        let history = History(library: library, limit: 2)
        await history.read()
        #expect(history.changes.count == 2 && history.hasMore)
        try steer("delay", "0.5")
        async let refresh: Void = history.read()
        _ = try await pid()
        await history.readMore()
        await refresh
        #expect(history.changes.count > 2 && !history.isResting)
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
        browser.shelf = .activity
        await browser.start()
        browser.shelf = .changes
        let open = try #require(browser.history.unfinished.first)
        #expect(open.id == made && browser.change == made)
        #expect(open.why?.contains("~/.claude/settings.json") == true)
        #expect(open.next.map { $0.args } == [["undo", made, "--let-go"]])

        try await rested(browser)
        // What the row still offers is refused when something came in between.
        browser.history.take(.init(say: "Take it back", args: ["undo", made]), of: open)
        try await settle()
        #expect(library.complaints[.change(made)]?.said.contains("~/.claude/settings.json") == true)
        #expect(try Data(contentsOf: settings) == edited)

        try await rested(browser)
        browser.history.take(open.next[0], of: open)
        try await settle()
        await browser.reread()
        #expect(browser.history.unfinished.isEmpty)
        #expect(browser.history.changes.first { $0.id == made }?.state == .letGo)
        #expect(try Data(contentsOf: settings) == edited)
    }
}
