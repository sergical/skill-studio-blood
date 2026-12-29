import Foundation
import Testing

@testable import SkillStudio

/// The switches and the list against the real stand-in program, without a window. `window/run.sh test` builds it first.
final class LibraryTests {
    private let folder: URL
    private let program: Program
    private let library: Library

    init() throws {
        folder = URL.temporaryDirectory.appending(path: "standin-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let file = try #require(ProcessInfo.processInfo.environment["STANDIN_PROGRAM"], "run window/run.sh test")
        program = Program(file: URL(filePath: file), environment: .custom(["STANDIN": folder.path]), patience: .seconds(2), grace: .seconds(1))
        library = Library(program: program)
    }

    deinit { try? FileManager.default.removeItem(at: folder) }

    @Test func `a switch moves only when the program has answered, and the last of quick presses wins`() async throws {
        await library.look()
        try steer("delay", "100")
        let codex = try place("pdf", "codex")
        let claude = try place("pdf", "claude")
        library.press(.off, at: codex)
        #expect(state(codex) == .automatic)
        library.press(.automatic, at: codex)
        library.press(.off, at: codex)
        library.press(.ask, at: codex)
        library.press(.off, at: claude)
        try await settle()
        #expect(state(codex) == .ask)
        #expect(state(claude) == .off)
        // What the window shows is what the program has. The other skill called pdf is as it was.
        let shown = library.skills
        await library.look()
        #expect(library.skills == shown)
        #expect(shown.count { $0.name == "pdf" && $0.all.state == .automatic } == 1)
    }

    @Test func `the program's words stand at the switch when it did nothing or only a part, and undo takes that part back`() async throws {
        await library.look()
        let codex = try place("release-notes", "codex")
        library.press(.off, at: codex)
        let all = try place("translate", nil)
        library.press(.off, at: all)
        try await settle()
        #expect(state(codex) == .automatic)
        #expect(library.complaints[codex]?.said.hasPrefix("Nothing was changed. ~/.codex/config.toml") == true)

        #expect(state(try place("translate", "claude")) == .off)
        #expect(state(try place("translate", "codex")) == .automatic)
        #expect(library.complaints[all]?.said == "translate is off for every agent but Codex, which still has it as before.")
        #expect(library.complaints[all]?.left.map(\.agent) == ["codex"])

        library.undo()
        try await settle()
        #expect(state(try place("translate", "claude")) == .automatic)
        #expect(library.complaints[all] == nil)
        #expect(library.skills == (try await program.list()).content.skills)

        // What it did not do concerns every agent.
        let slides = try place("slides", nil)
        library.press(.off, at: slides)
        try await settle()
        #expect(state(try place("slides", "claude")) == .off)
        #expect(library.complaints[slides]?.left.map(\.agent) == [nil])
    }

    /// `exit` is a whole answer that says Done, from a program that then crashed.
    @Test(arguments: [("crash", Trouble.crashed), ("hang", .silent), ("bad", .unreadable), ("exit", .crashed)])
    func `after the program broke no state counts, and the next press and look bring the truth back`(fault: String, trouble: Trouble) async throws {
        await library.look()
        let codex = try place("pdf", "codex")
        try steer("fault", fault)
        library.press(.off, at: codex)
        try await settle()
        await library.look()
        #expect(library.trouble == trouble)
        #expect(library.skills.count == 438)
        #expect(library.knowsNothing)

        try steer("fault", "")
        // The old list says Automatic. The program may have Off by now.
        library.press(.automatic, at: codex)
        try await settle()
        #expect(state(codex) == .automatic)
        await library.look()
        #expect(library.trouble == nil)
        #expect(shown(codex) == .told(.automatic))
    }

    @Test func `a look asked for during another one shows what changed meanwhile, and a folder that cannot be read keeps its skills`() async throws {
        await library.look()
        let before = try #require(library.skills.first)
        try steer("delay", "300")
        async let first: Void = library.look()
        _ = try await pid()
        // The first look has read its files and not answered yet.
        try steer("text", "Edited")
        await library.look()
        await first
        // The page asks for the text again when the mark is another one.
        #expect(library.skills.first?.mark != before.mark)
        #expect(try await library.text(of: before.id) == "Edited")

        let rows = library.skills.map(\.id)
        let terraform = try place("terraform-plan", nil)
        try steer("unread", "/Users/me/src/shop")
        await library.look()
        #expect(library.skills.map(\.id) == rows)
        #expect(shown(terraform) == .unknown)
        #expect(shown(try place("api-docs", nil)) == .told(.automatic))
    }

    @Test func `a page's program ends with the page, and a change that does not end is ended before the next one`() async throws {
        await library.look()
        let codex = try place("pdf", "codex")
        // A program it left behind still holds its output.
        try steer("fault", "child")
        await library.look()
        #expect(library.trouble == nil)
        try steer("fault", "")

        try steer("delay", "20000")
        let page = Task { [program] in try await program.text(of: codex.skill) }
        let reading = try await pid()
        page.cancel()
        _ = await page.result
        for _ in 0..<100 where kill(reading, 0) == 0 { try await Task.sleep(for: .milliseconds(10)) }
        #expect(kill(reading, 0) != 0)

        // Slower than patience: it is asked to stop, and still tells what it did. The program it started does not live on.
        try steer("fault", "helper")
        library.press(.off, at: codex)
        try await settle()
        let helper = try #require(pid_t(String(contentsOf: folder.appending(path: "helper"), encoding: .utf8).trimmingCharacters(in: .newlines)))
        #expect(kill(helper, 0) != 0)
        #expect(state(codex) == .off)
        #expect(library.complaints.isEmpty)

        // It does its work, says nothing and does not stop when asked. The list from before would still say Off.
        try FileManager.default.removeItem(at: folder.appending(path: "pid"))
        try steer("fault", "deaf")
        library.press(.ask, at: codex)
        let changing = try await pid()
        try steer("fault", "")
        try steer("delay", "")
        let docx = try place("docx", "codex")
        library.press(.ask, at: docx)
        try await settle()
        #expect(kill(changing, 0) != 0)
        #expect(library.complaints[codex]?.said == Trouble.silent.words)
        #expect(shown(codex) == .told(.ask))
        #expect(shown(docx) == .told(.ask))

        library.undo()
        try await settle()
        #expect(shown(docx) == .told(.off))
        #expect(shown(codex) == .told(.ask))
    }

    private func steer(_ name: String, _ words: String) throws {
        try words.write(to: folder.appending(path: name), atomically: true, encoding: .utf8)
    }

    /// The process number of the run that waits now.
    private func pid() async throws -> pid_t {
        let file = folder.appending(path: "pid")
        for _ in 0..<500 {
            if let number = try? pid_t(String(contentsOf: file, encoding: .utf8)) { return number }
            try await Task.sleep(for: .milliseconds(10))
        }
        throw CocoaError(.fileNoSuchFile)
    }

    /// The first skill of this name, for one agent or for all.
    private func place(_ name: String, _ agent: Agent.ID?) throws -> Library.Place {
        Library.Place(skill: try #require(library.skills.first { $0.name == name }).id, agent: agent)
    }

    private func state(_ place: Library.Place) -> Want? {
        library.skill(place.skill)?.each.first { $0.agent == place.agent }?.state
    }

    /// What the window shows, which may be that nobody knows.
    private func shown(_ place: Library.Place) -> Library.Shown? {
        guard let skill = library.skill(place.skill) else { return nil }
        let one = skill.each.first { $0.agent == place.agent }
        return library.shown(one ?? skill.all, of: skill.id)
    }

    /// Waits until every press is answered.
    private func settle() async throws {
        for _ in 0..<1000 where library.isBusy { try await Task.sleep(for: .milliseconds(10)) }
    }
}
