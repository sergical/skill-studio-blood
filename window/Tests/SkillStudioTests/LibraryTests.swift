import Foundation
import Testing

@testable import SkillStudio

/// The switches and the list against the real stand-in program, without a window. `window/run.sh test` builds it first.
struct LibraryTests {
    private let folder: URL
    private let library: Library

    init() throws {
        folder = URL.temporaryDirectory.appending(path: "standin-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let program = try #require(ProcessInfo.processInfo.environment["STANDIN_PROGRAM"], "run window/run.sh test")
        library = Library(program: Program(file: URL(filePath: program), environment: ["STANDIN": folder.path], patience: .seconds(1)))
    }

    @Test func `a switch moves only when the program has answered, and the last of quick presses wins`() async throws {
        await library.look()
        try steer("delay", "100")
        let codex = Library.Place(skill: "pdf", agent: "codex")
        library.press(.off, at: codex)
        #expect(state(of: codex) == .automatic)
        library.press(.ask, at: codex)
        library.press(.automatic, at: codex)
        library.press(.off, at: codex)
        library.press(.ask, at: Library.Place(skill: "pdf", agent: "claude"))
        try await settle(codex)
        #expect(state(of: codex) == .off)
        #expect(state(of: Library.Place(skill: "pdf", agent: "claude")) == .ask)
        // What the window shows is what the program has.
        let shown = library.skills
        await library.look()
        #expect(library.skills == shown)
    }

    @Test func `a refusal is shown in the program's words and the switch stays`() async throws {
        await library.look()
        let codex = Library.Place(skill: "release-notes", agent: "codex")
        library.press(.off, at: codex)
        try await settle(codex)
        #expect(state(of: codex) == .automatic)
        #expect(library.refusals[codex]?.hasPrefix("Nothing was changed. ~/.codex/config.toml") == true)
    }

    @Test(arguments: [("crash", Trouble.crashed), ("hang", .silent), ("bad", .unreadable)])
    func `the old list stays when the program fails, and a retry brings it back`(fault: String, trouble: Trouble) async throws {
        await library.look()
        try steer("fault", fault)
        await library.look()
        #expect(library.trouble == trouble)
        #expect(library.skills.count == 438)
        try steer("fault", "")
        await library.look()
        #expect(library.trouble == nil)
    }

    private func steer(_ name: String, _ words: String) throws {
        try words.write(to: folder.appending(path: name), atomically: true, encoding: .utf8)
    }

    private func state(of place: Library.Place) -> Want? {
        library.skill(place.skill)?.agents.first { $0.agent == place.agent }?.state
    }

    /// Waits until every press on this skill is answered.
    private func settle(_ place: Library.Place) async throws {
        for _ in 0..<500 where library.agents.contains(where: { library.isWaiting(at: Library.Place(skill: place.skill, agent: $0.id)) }) {
            try await Task.sleep(for: .milliseconds(10))
        }
    }
}
