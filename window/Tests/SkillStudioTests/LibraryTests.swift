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
        program = Program(file: URL(filePath: file), environment: .custom(["STANDIN": folder.path]), patience: .seconds(2))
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

    @Test func `the program's words stand at the switch when it did nothing, or only a part`() async throws {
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
        #expect(library.unsure.count == 438)

        try steer("fault", "")
        // The old list says Automatic. The program may have Off by now.
        library.press(.automatic, at: codex)
        try await settle()
        #expect(state(codex) == .automatic)
        await library.look()
        #expect(library.trouble == nil)
        #expect(library.unsure.isEmpty)
        #expect(state(codex) == .automatic)
    }

    @Test func `a look asked for during another one shows what changed meanwhile`() async throws {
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
    }

    @Test func `a program ends with the question: a page at once, a change by itself`() async throws {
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

        // Slower than patience: it is asked to stop, and still tells what it did.
        library.press(.off, at: codex)
        try await settle()
        #expect(state(codex) == .off)
        #expect(library.complaints.isEmpty)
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

    /// Waits until every press is answered.
    private func settle() async throws {
        for _ in 0..<1000 where library.isBusy { try await Task.sleep(for: .milliseconds(10)) }
    }
}
