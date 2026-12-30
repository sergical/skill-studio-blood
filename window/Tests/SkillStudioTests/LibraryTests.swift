import Foundation
import Subprocess
import Testing

@testable import SkillStudio

/// The switches, the list and the page against the real program on a made-up home, without a window. What the real one
/// cannot be made to do, `Tests/standin.sh` does to its answers. `window/run.sh test` builds the program first.
final class LibraryTests {
    private let home: URL
    private let program: Program
    private let library: Library

    init() async throws {
        let real = try #require(ProcessInfo.processInfo.environment["REAL_PROGRAM"], "run window/run.sh test")
        let window = URL(filePath: #filePath).appending(path: "../../..").standardizedFileURL
        // The real place: there the program shortens it to ~.
        let temporary = try #require(realpath(URL.temporaryDirectory.path, nil).map { String(cString: $0) })
        home = URL(filePath: temporary).appending(path: "skill-studio-\(UUID().uuidString)")
        let made = try await Subprocess.run(
            .path("/usr/bin/python3"), arguments: [window.appending(path: "checks/home.py").path, home.path, real], output: .discarded, error: .string(limit: 1 << 16))
        try #require(made.terminationStatus.isSuccess, "\(made.standardError)")
        try FileManager.default.createDirectory(at: home.appending(path: "standin"), withIntermediateDirectories: true)
        program = Program(
            file: window.appending(path: "Tests/standin.sh"), environment: .custom(["HOME": home.path, "PATH": "/usr/bin:/bin", "REAL_PROGRAM": real]),
            folder: home.path, patience: .seconds(3), grace: .seconds(1))
        library = Library(program: program)
    }

    deinit { try? FileManager.default.removeItem(at: home) }

    @Test func `a switch moves only when the program has answered, the last of quick presses wins, and undo gives the old bytes`() async throws {
        await library.look()
        let config = home.appending(path: ".codex/config.toml")
        let before = try Data(contentsOf: config)
        try steer("delay", "0.1")
        let codex = try place("api-docs", "codex")
        let claude = try place("api-docs", "claude")
        library.press(.off, at: codex)
        #expect(state(codex) == .automatic)
        library.press(.automatic, at: codex)
        library.press(.ask, at: codex)
        library.press(.off, at: codex)
        library.press(.off, at: claude)
        try await settle()
        #expect(state(codex) == .off)
        #expect(state(claude) == .off)
        #expect(try String(contentsOf: config, encoding: .utf8).contains("name = \"api-docs\"\nenabled = false"))
        // What the window shows is what the program has.
        let shown = library.skills
        await library.look()
        #expect(library.skills == shown)

        library.undo()
        library.undo()
        try await settle()
        #expect(state(codex) == .automatic)
        #expect(state(claude) == .automatic)
        #expect(!library.canUndo)
        #expect(try Data(contentsOf: config) == before)
    }

    @Test func `the program's words stand at the switch when it did nothing or only a part, and undo takes that part back`() async throws {
        try write(".pi/agent/settings.json", #"{"skills":["!api-*"]}"#)
        await library.look()
        let pi = try place("api-docs", "pi")
        _ = try await program.set(pi.skill, to: .off, for: "pi")
        await library.look()
        let all = try place("api-docs", nil)
        library.press(.ask, at: all)
        try await settle()
        #expect(state(try place("api-docs", "claude")) == .ask)
        #expect(state(pi) == .off)
        #expect(library.complaints[all]?.left.map(\.agent) == ["pi"])
        library.undo()
        try await settle()
        #expect(state(try place("api-docs", "claude")) == .automatic)
        #expect(library.complaints[all] == nil)

        let folder = home.appending(path: ".codex").path
        try FileManager.default.setAttributes([.posixPermissions: 0o444], ofItemAtPath: folder + "/config.toml")
        try FileManager.default.setAttributes([.posixPermissions: 0o555], ofItemAtPath: folder)
        defer { try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: folder) }
        let codex = try place("changelog", "codex")
        library.press(.off, at: codex)
        try await settle()
        #expect(state(codex) == .automatic)
        #expect(library.complaints[codex]?.said.contains("~/.codex/config.toml") == true)
    }

    /// `exit` is a whole answer that says Done, from a program that then crashed.
    @Test(arguments: [("crash", Trouble.crashed), ("hang", .silent), ("bad", .unreadable), ("exit", .crashed), ("newer", .newer)])
    func `after the program broke no state counts, and the next press and look bring the truth back`(fault: String, trouble: Trouble) async throws {
        await library.look()
        let count = library.skills.count
        let codex = try place("pdf", "codex")
        try steer("fault", fault)
        library.press(.off, at: codex)
        try await settle()
        #expect(library.trouble == trouble)
        #expect(library.skills.count == count)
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

    @Test func `a change without data is done, and the window asks for the whole list`() async throws {
        await library.look()
        let codex = try place("api-docs", "codex")
        try steer("fault", "null")
        try steer("delay", "0.5")
        library.press(.off, at: codex)
        _ = try await pid()
        try steer("fault", "")
        try steer("delay", "")
        try await settle()
        #expect(library.complaints.isEmpty)
        #expect(library.trouble == nil)
        #expect(shown(codex) == .told(.off))
        library.undo()
        try await settle()
        #expect(shown(codex) == .told(.automatic))

        // A list without data is a broken one.
        try steer("fault", "null")
        await library.look()
        #expect(library.trouble == .unreadable)
    }

    @Test func `a look asked for during another one shows what changed meanwhile, and what cannot be read keeps its skills`() async throws {
        await library.look()
        let before = try #require(library.skills.first)
        try steer("delay", "0.3")
        async let first: Void = library.look()
        _ = try await pid()
        // The first look has read its files and not answered yet.
        try write(".agents/skills/accessibility-check/SKILL.md", "---\nname: accessibility-check\ndescription: Edited.\n---\nEdited")
        await library.look()
        await first
        // The page asks for the text again when the mark is another one.
        #expect(library.skills.first?.mark != before.mark)
        #expect(try await library.page(of: before.id).text.contains("Edited"))

        try steer("delay", "")
        let rows = library.skills.map(\.id)
        // A file below the folder of one skill, and a folder with another one in it.
        for closed in [".agents/skills/bug-report/SKILL.md", ".agents/skills/changelog"] {
            try FileManager.default.setAttributes([.posixPermissions: 0], ofItemAtPath: home.appending(path: closed).path)
        }
        defer { try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: home.appending(path: ".agents/skills/changelog").path) }
        await library.look()
        #expect(library.skills.map(\.id) == rows)
        #expect(shown(try place("bug-report", nil)) == .unknown)
        #expect(shown(try place("changelog", nil)) == .unknown)
        #expect(shown(try place("api-docs", nil)) == .told(.automatic))
    }

    @Test func `a page's program ends with the page, and a change that does not end is ended before the next one`() async throws {
        await library.look()
        let codex = try place("api-docs", "codex")
        // A program it left behind still holds its output.
        try steer("fault", "child")
        await library.look()
        #expect(library.trouble == nil)
        try steer("fault", "")

        try steer("delay", "20")
        let page = Task { [program] in try await program.page(of: codex.skill) }
        let reading = try await pid()
        page.cancel()
        _ = await page.result
        for _ in 0..<100 where kill(reading, 0) == 0 { try await Task.sleep(for: .milliseconds(10)) }
        #expect(kill(reading, 0) != 0)

        // Slower than patience: it is asked to stop, and still tells what it did. The program it started does not live on.
        try steer("fault", "helper")
        library.press(.off, at: codex)
        try await settle()
        let helper = try #require(pid_t(String(contentsOf: home.appending(path: "standin/helper"), encoding: .utf8).trimmingCharacters(in: .newlines)))
        #expect(kill(helper, 0) != 0)
        #expect(state(codex) == .off)
        #expect(library.complaints.isEmpty)

        // It does its work, says nothing and does not stop when asked. The list from before would still say Off.
        try steer("fault", "deaf")
        library.press(.ask, at: codex)
        let changing = try await pid()
        try steer("fault", "")
        try steer("delay", "")
        let other = try place("bug-report", "codex")
        library.press(.ask, at: other)
        try await settle()
        #expect(kill(changing, 0) != 0)
        #expect(library.complaints[codex]?.said == Trouble.silent.words)
        #expect(shown(codex) == .told(.ask))
        #expect(shown(other) == .told(.ask))

        library.undo()
        try await settle()
        #expect(shown(other) == .told(.automatic))
        #expect(shown(codex) == .told(.ask))
    }

    @Test func `the page of a skill tells its source, its uses, its faults and a script that may hide code`() async throws {
        await library.look()
        func page(_ name: String) async throws -> Page { try await library.page(of: place(name, nil).skill) }
        let changelog = try await page("changelog")
        #expect(changelog.record.sources == ["acme/writing"])
        #expect(changelog.record.used?.sessions == 0)
        #expect(changelog.scripts.mayHide.isEmpty)
        let review = try await page("code-review")
        #expect(review.record.sources == [])
        #expect(review.record.used?.sessions == 3)
        #expect(review.record.used?.agents == ["codex"])
        // No agent that can load it left a history, which is not the same as no use.
        #expect(try await page("tools:drill").record.used == nil)
        #expect(try await page("image-resize").scripts.mayHide.map(\.file) == ["scripts/setup.js"])
        let notes = try #require(library.skill(place("meeting-notes", nil).skill))
        #expect(notes.header?.faults.map(\.line) == [3])
        #expect(notes.header?.faults.first?.agents == ["pi"])
        // Two copies of one name are two rows.
        let pdf = library.skills.filter { $0.name == "pdf" }
        #expect(pdf.map(\.folder) == ["~/.agents/skills/pdf", "~/.claude/skills/pdf"])
        #expect(library.twins(of: pdf[0]) == [pdf[1]])
    }

    @Test func `the folder of an agent that the login shell moved is found, and a silent shell is told`() async throws {
        try write("moved/config.toml", "")
        try write("moved/skills/elsewhere/SKILL.md", "---\nname: elsewhere\ndescription: Lies in the moved folder.\n---\n")
        try write(".zprofile", "export CODEX_HOME=\"$HOME/moved\"\n")
        try write(".zshrc", "echo Welcome\n")
        let opened = Library(program: program, shell: "/bin/zsh")
        await opened.open()
        #expect(!opened.isShellSilent)
        #expect(opened.skills.contains { $0.name == "elsewhere" })

        // The files of a shell can wait for something that never comes.
        try write(".zshrc", "sleep 60\n")
        let unheard = Library(program: program, shell: "/bin/zsh")
        await unheard.open()
        #expect(unheard.isShellSilent)
        #expect(!unheard.skills.isEmpty)
        try write(".zshrc", "")
        await unheard.open()
        #expect(!unheard.isShellSilent)
        #expect(unheard.skills.contains { $0.name == "elsewhere" })
    }

    private func write(_ path: String, _ words: String) throws {
        let file = home.appending(path: path)
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try words.write(to: file, atomically: true, encoding: .utf8)
    }

    private func steer(_ name: String, _ words: String) throws {
        // Of the run that comes, not of one before it.
        try? FileManager.default.removeItem(at: home.appending(path: "standin/pid"))
        try write("standin/\(name)", words)
    }

    /// The process number of the run that waits now.
    private func pid() async throws -> pid_t {
        let file = home.appending(path: "standin/pid")
        for _ in 0..<500 {
            if let number = try? pid_t(String(contentsOf: file, encoding: .utf8).trimmingCharacters(in: .newlines)) { return number }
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
        for _ in 0..<2000 where library.isBusy { try await Task.sleep(for: .milliseconds(10)) }
    }
}
