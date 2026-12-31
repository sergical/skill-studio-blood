import CoreServices
import Foundation
import Observation
import Subprocess
import Testing

@testable import SkillStudio

/// The switches, the list and the page against the real program on a made-up home, without a window. What the real one
/// cannot be made to do, `Tests/standin.sh` does to its answers. `window/run.sh test` builds the program first.
final class LibraryTests {
    let home: URL
    let program: Program
    private(set) var library: Library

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
            folder: home.path, patience: .seconds(60), grace: .seconds(1))
        library = Library(program: program)
    }

    /// For a program that does not answer. All other tests wait long, as an answer can take seconds while other programs keep the Mac busy.
    private func impatient() -> Library {
        var program = program
        program.patience = .seconds(6)
        return Library(program: program)
    }

    deinit { try? FileManager.default.removeItem(at: home) }

    @Test func `settings that Git tracks change only after a yes, also when the change is made again`() async throws {
        let git = try await Subprocess.run(
            .path("/usr/bin/git"), arguments: ["-C", home.appending(path: ".codex").path, "init", "-q"], environment: .custom(["HOME": home.path]), output: .discarded)
        try #require(git.terminationStatus.isSuccess)
        let add = try await Subprocess.run(
            .path("/usr/bin/git"), arguments: ["-C", home.appending(path: ".codex").path, "add", "config.toml"], environment: .custom(["HOME": home.path]), output: .discarded)
        try #require(add.terminationStatus.isSuccess)
        await library.look()
        let config = home.appending(path: ".codex/config.toml")
        let before = try Data(contentsOf: config)
        let codex = try place("api-docs", "codex")
        library.press(.off, at: codex)
        try await settle()
        #expect(library.consent != nil && state(codex) == .automatic)
        #expect(try Data(contentsOf: config) == before)
        library.allow()
        try await settle()
        #expect(library.consent == nil && state(codex) == .off)
        library.undo()
        try await settle()
        #expect(try Data(contentsOf: config) == before)
        library.redo()
        try await settle()
        #expect(library.consent != nil && state(codex) == .automatic)
        library.allow()
        try await settle()
        #expect(state(codex) == .off)

        // The yes is for the change that was asked about, also when Undo is pressed right after Redo.
        let other = try place("release-notes", "codex")
        library.press(.off, at: other)
        try await settle()
        library.allow()
        try await settle()
        library.undo()
        try await settle()
        library.redo()
        library.undo()
        try await settle()
        #expect(library.consent != nil && state(codex) == .off && state(other) == .automatic)
        library.allow()
        try await settle()
        #expect(state(codex) == .off && state(other) == .automatic)
    }

    @Test func `a switch moves only when the program has answered, the last of quick presses wins, undo gives the old bytes, and redo the new ones`() async throws {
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

        let changed = try Data(contentsOf: config)
        library.undo()
        library.undo()
        try await settle()
        #expect(state(codex) == .automatic)
        #expect(state(claude) == .automatic)
        #expect(!library.canUndo)
        #expect(try Data(contentsOf: config) == before)

        // The last one that was taken back comes first.
        library.redo()
        try await settle()
        #expect(try Data(contentsOf: config) == changed)
        #expect(state(claude) == .automatic)
        #expect(library.note?.words == "Made again: Off")
        library.redo()
        try await settle()
        #expect(state(claude) == .off)
        #expect(!library.canRedo)

        // Somebody takes back another change in a terminal. The program's own redo would make that one again.
        library.undo()
        try await settle()
        let other = try await program.set(try place("pdf", "codex").skill, to: .off, for: "codex")
        _ = try await program.take(["undo", try #require(other.undo)])
        library.redo()
        try await settle()
        #expect(state(claude) == .automatic)
        #expect(library.complaints[claude]?.said.contains("cannot be made again") == true)
        #expect(state(try place("pdf", "codex")) == .automatic)

        // The way stays open after a press that changes nothing, but not after one that does.
        library.press(.off, at: codex)
        try await settle()
        #expect(library.canRedo)
        library.press(.ask, at: codex)
        #expect(!library.canRedo)
        try await settle()
        #expect(!library.canRedo)
    }

    @Test func `the program's words stand at the switch when it did nothing or only a part, and its undo takes that part back`() async throws {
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
        // Not the newest change any more, and one that a later change stands on.
        let part = try #require(library.complaints[all]?.undo)
        let later = try place("api-docs", "codex")
        library.press(.off, at: later)
        try await settle()
        library.undo(part)
        try await settle()
        #expect(state(try place("api-docs", "claude")) == .ask)
        #expect(library.complaints[all]?.said.contains("api-docs") == true)
        #expect(library.complaints[all]?.undo == part)
        library.press(.ask, at: later)
        library.undo()
        library.undo()
        library.press(.off, at: try place("changelog", "claude"))
        library.undo(part)
        try await settle()
        #expect(state(try place("api-docs", "claude")) == .automatic)
        #expect(state(try place("changelog", "claude")) == .off)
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
        library = impatient()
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
        // A page tells about its own skill, and of no number.
        _ = try await library.page(of: codex.skill)
        #expect(shown(codex) != .unknown)
        #expect(Browser(library: library).count(on: .all) == nil)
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
        // The change has answered, and the list has not.
        _ = try await pid()
        #expect(shown(codex) == .unknown)
        #expect(library.knowsNothing)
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
        let browser = Browser(library: library)
        browser.shelf = .all
        #expect(browser.shown.count == rows.count)
        #expect(browser.count(on: .all) == rows.count - 2)
        #expect(shown(try place("bug-report", nil)) == .unknown)
        #expect(shown(try place("changelog", nil)) == .unknown)
        #expect(shown(try place("api-docs", nil)) == .told(.automatic))

        // Codex may have a copy there that nobody can see. pi does not look there.
        let copy = try #require(library.skills.last { $0.name == "pdf" })
        func loads(_ agent: Agent.ID) throws -> Bool? { library.loads(try #require(copy.each.first { $0.agent == agent })) }
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: home.appending(path: ".agents/skills/changelog").path)
        try FileManager.default.setAttributes([.posixPermissions: 0o644], ofItemAtPath: home.appending(path: ".agents/skills/bug-report/SKILL.md").path)
        await library.look()
        #expect(try loads("codex") == false)
        let closed = home.appending(path: ".codex/skills")
        try FileManager.default.createDirectory(at: closed, withIntermediateDirectories: true, attributes: [.posixPermissions: 0])
        defer { try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: closed.path) }
        // The page alone tells it too.
        _ = try await library.page(of: copy.id)
        #expect(try loads("codex") == nil)
        #expect(try loads("pi") == false)
    }

    @Test func `a page brings its row up to date, but not after a newer change, and a skill that is gone leaves the list`() async throws {
        await library.look()
        let codex = try place("api-docs", "codex")
        _ = try await program.set(codex.skill, to: .ask, for: "codex")
        _ = try await library.page(of: codex.skill)
        #expect(state(codex) == .ask)

        try steer("delay", "1.5")
        async let page = library.page(of: codex.skill)
        _ = try await pid()
        try steer("delay", "")
        library.press(.off, at: codex)
        try await settle()
        _ = try await page
        #expect(state(codex) == .off)

        // After a look that broke, the page from before it tells nothing about now.
        try steer("delay", "1")
        async let old = library.page(of: codex.skill)
        _ = try await pid()
        try steer("fault", "crash")
        await library.look()
        _ = try await old
        #expect(shown(codex) == .unknown)
        try steer("fault", "")
        try steer("delay", "")
        await library.look()

        try FileManager.default.removeItem(at: home.appending(path: ".agents/skills/bug-report"))
        let gone = try place("bug-report", nil).skill
        await #expect(throws: Trouble.self) { try await library.page(of: gone) }
        #expect(library.skill(gone) == nil)
    }

    @Test func `at the end the change that runs is finished, and none that waits is begun`() async throws {
        await library.look()
        let (codex, other) = (try place("api-docs", "codex"), try place("changelog", "codex"))
        try steer("delay", "3")
        library.press(.off, at: codex)
        library.press(.off, at: other)
        _ = try await pid()
        #expect(!library.stop())
        await library.stopped()
        try await settle()
        #expect(library.stop())
        try steer("delay", "")
        let next = Program(file: program.file, environment: program.environment, folder: program.folder)
        let rows = try await next.list().content.skills
        func now(_ place: Library.Place) -> Want? { rows.first { $0.id == place.skill }?.each.first { $0.agent == "codex" }?.state }
        #expect(now(codex) == .off)
        #expect(now(other) == .automatic)
    }

    @Test func `a page's program ends with the page, and a change that does not end is ended before the next one`() async throws {
        library = impatient()
        await library.look()
        let codex = try place("api-docs", "codex")
        // A program it left behind still holds its output.
        try steer("fault", "child")
        await library.look()
        #expect(library.trouble == nil)
        try steer("fault", "")

        try steer("delay", "20")
        let page = Task { [program] in try await program.show(codex.skill) }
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

    @Test func `the folder of an agent that the login shell moved is found, and nothing changes while the shell is silent`() async throws {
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
        let unheard = Library(program: program, shell: "/bin/zsh", shellPatience: .seconds(1))
        async let opening: Void = unheard.open()
        while !unheard.isAskingShell { await Task.yield() }
        async let again: Void = unheard.look()
        try await Task.sleep(for: .milliseconds(600))
        #expect(unheard.skills.isEmpty)
        _ = await (opening, again)
        #expect(unheard.isShellSilent)
        let codex = Library.Place(skill: try #require(unheard.skills.first).id, agent: "codex")
        unheard.press(.off, at: codex)
        #expect(!unheard.isBusy)
        #expect(!unheard.canChange)

        // Either the shell tells after all, or the person says that nothing was moved.
        let trusting = Library(program: program, shell: "/bin/zsh", shellPatience: .milliseconds(100))
        await trusting.open()
        trusting.useUsualFolders()
        #expect(trusting.canChange)
        #expect(!trusting.isShellSilent)
        try write(".zshrc", "")
        try steer("delay", "0.5")
        // One that began before the shell has told, as after an event of macOS, reads the usual folders.
        async let early: Void = unheard.look()
        _ = try await pid()
        async let telling: Void = unheard.open()
        // The shell has told, and only a list from the folders it told of counts.
        try await until { !unheard.isShellSilent }
        #expect(!unheard.canChange && unheard.knowsNothing)
        try await until { unheard.canChange || !unheard.knowsNothing }
        #expect(unheard.canChange)
        await early
        await telling
        #expect(unheard.canChange)
        #expect(unheard.skills.contains { $0.name == "elsewhere" })
    }

    /// macOS tells a watch of each path once here, and nothing else does: so what our side drops is missing.
    private func tell(_ library: Library, of path: String) throws {
        try #require(library.watch).hear([(home.appending(path: path).path, FSEventStreamEventFlags(kFSEventStreamEventFlagItemModified))])
    }

    @Test func `each path that macOS names once brings what is there now, and an agent's log is nothing to look at`() async throws {
        await library.open()
        #expect(library.isFollowing)
        // What we ask macOS to watch: all that `list` names, which holds each place below.
        func isWatched(_ path: String) async throws -> Bool {
            let at = home.appending(path: path).path
            return try await program.list().content.watch.contains { at == $0 || at.hasPrefix($0 + "/") }
        }
        let asked = try await program.list().content.watch
        #expect(library.watch?.paths == asked)
        for path in [".agents/skills/pdf/SKILL.md", ".codex/config.toml", ".grok/skills/far"] { #expect(try await isWatched(path), "\(path)") }
        for log in [".codex/sessions/2026/new.jsonl", ".claude/projects/x/new.jsonl", ".pi/agent/sessions/x/new.jsonl", ".local/share/opencode/x.db-wal"] {
            try write(log, "{}\n")
            #expect(try await !isWatched(log), "\(log)")
        }

        // From here on macOS itself is not asked.
        try steer("fault", "unwatched")
        await library.look()
        #expect(!library.isFollowing)
        let pdf = try place("pdf", "codex")
        func looksOnce(after ran: Int) async throws -> Bool {
            try await until { !library.isLooking && (try? runs("list")) != ran }
            return try runs("list") == ran + 1
        }
        /// One change on the disk, one event, and then one look.
        func once(_ path: String, _ change: () throws -> Void) async throws {
            let ran = try runs("list")
            try change()
            try tell(library, of: path)
            #expect(try await looksOnce(after: ran), "\(path)")
        }
        try await once(".agents/skills/pdf/SKILL.md") { try write(".agents/skills/pdf/SKILL.md", "---\nname: pdf\ndescription: Renamed over the old one.\n---\n") }
        #expect(library.skill(pdf.skill)?.about == "Renamed over the old one.")
        _ = try await program.set(pdf.skill, to: .off, for: "codex")
        try await once(".codex/config.toml") {}
        #expect(state(pdf) == .off)
        // Grok Build has no folder here yet, and this one is a link to a skill elsewhere.
        try write("work/far/SKILL.md", "---\nname: far\ndescription: Far away.\n---\n")
        try await once(".grok/skills/far") {
            try FileManager.default.createDirectory(at: home.appending(path: ".grok/skills"), withIntermediateDirectories: true)
            try FileManager.default.createSymbolicLink(at: home.appending(path: ".grok/skills/far"), withDestinationURL: home.appending(path: "work/far"))
        }
        #expect(library.skills.contains { $0.name == "far" })
        try await once("work/far/SKILL.md") { try FileManager.default.removeItem(at: home.appending(path: "work/far")) }
        #expect(!library.skills.contains { $0.name == "far" })
        try steer("fault", "")
        #expect(try await isWatched("work/far/SKILL.md"))
        try steer("fault", "unwatched")

        // The same answer is told to nobody.
        let told = Told()
        withObservationTracking {
            _ = (library.skills, library.agents, library.unread, library.hasList, library.trouble, library.remark, library.knowsNothing, library.isKnown(pdf.skill))
        } onChange: { told.isTold = true }
        try await once(".agents/skills/pdf/notes.txt") { try write(".agents/skills/pdf/notes.txt", "x") }
        #expect(!told.isTold)

        // The end of the history is no change, but an event beside it is, and so is one that names nothing because macOS lost some.
        let watch = try #require(library.watch)
        watch.hear([("", FSEventStreamEventFlags(kFSEventStreamEventFlagHistoryDone))])
        #expect(!library.isLooking)
        for lost in [kFSEventStreamEventFlagMustScanSubDirs | kFSEventStreamEventFlagUserDropped, kFSEventStreamEventFlagRootChanged] {
            let ran = try runs("list")
            watch.hear([("", FSEventStreamEventFlags(kFSEventStreamEventFlagHistoryDone)), ("/", FSEventStreamEventFlags(lost))])
            #expect(try await looksOnce(after: ran))
        }
    }

    /// The one test in which macOS itself has to tell. While many programs write it loses events, once 19 of 20, and tells others a minute late, so the edit is made anew ten times a second until one of them is heard:
    /// it shows that macOS reaches us, and does not prove that no edit is missed. That our side drops none is in the test above, and coming back to the window reads all again.
    @Test func `an edit is shown through the real events of macOS, also after macOS had refused to tell`() async throws {
        await library.open()
        #expect(library.isFollowing)
        try steer("fault", "unwatched")
        await library.look()
        #expect(!library.isFollowing)
        try steer("fault", "")
        await library.open()
        #expect(library.isFollowing)
        try await until(steps: 12_000) { library.skills.contains { $0.about == "Heard again." } } again: { try write(".agents/skills/pdf/SKILL.md", "---\nname: pdf\ndescription: Heard again.\n---\n") }
    }

    @Test(arguments: ["replaced twice", "its folder replaced"])
    func `the link that an agent's folder goes through may be replaced, and other files beside it are nothing to look at`(how: String) async throws {
        let files = FileManager.default
        func link(_ at: String, to name: String) throws { try files.createSymbolicLink(atPath: home.appending(path: at).path, withDestinationPath: "../moved/\(name)") }
        func move(_ from: String, over to: String) { #expect(rename(home.appending(path: from).path, home.appending(path: to).path) == 0) }
        for name in ["a", "b"] { try write("moved/\(name)/skills/in-\(name)/SKILL.md", "---\nname: in-\(name)\ndescription: Here.\n---\n") }
        for folder in ["way", "new"] { try files.createDirectory(at: home.appending(path: folder), withIntermediateDirectories: false) }
        try link("way/now", to: "a")
        var moved = program
        moved.environment = program.environment.updating(["CODEX_HOME": home.appending(path: "way/now").path])
        let library = Library(program: moved)
        await library.open()
        #expect(library.skills.contains { $0.name == "in-a" })
        if how == "replaced twice" {
            try link("new/now", to: "a")
            move("new/now", over: "way/now")
            try write("moved/a/skills/in-a/SKILL.md", "---\nname: in-a\ndescription: Edited between.\n---\n")
            try tell(library, of: "moved/a/skills/in-a/SKILL.md")
            try await until { library.skills.contains { $0.about == "Edited between." } }
            try link("new/now", to: "b")
            move("new/now", over: "way/now")
        } else {
            try link("new/now", to: "b")
            move("way", over: "aside")
            move("new", over: "way")
        }
        try await until { library.skills.contains { $0.name == "in-b" } }

        let heard = try await listen(moved)
        for number in 0..<200 {
            try write("way/\(number).txt", "x")
            await Task.yield()
        }
        try link("way/next", to: "a")
        move("way/next", over: "way/now")
        let way = home.appending(path: "way").path
        try await until { heard.paths.contains { $0.hasPrefix(way) } }
        #expect(heard.paths.filter { $0.hasPrefix(way) } == [way + "/now"])
    }

    @Test func `a look waits for the change that runs, and one that failed is tried once more`() async throws {
        let library = Library(program: program, retryAfter: .milliseconds(300))
        // macOS tells nothing yet, so no look comes by itself while the runs are counted.
        try steer("fault", "unwatched")
        await library.open()
        #expect(library.hasList && !library.isFollowing)
        let count = library.skills.count
        try steer("fault", "crash")
        try write(".agents/skills/new/SKILL.md", "---\nname: new\ndescription: New.\n---\n")
        let started = try runs()
        await library.look()
        #expect(library.trouble == .crashed && library.skills.count == count)
        try await until { (try? runs()) == started + 2 }
        // A third one would come as soon after the second as that after the first.
        try await Task.sleep(for: .milliseconds(900))
        #expect(try runs() == started + 2)
        try steer("fault", "")
        await library.look()
        #expect(library.trouble == nil && library.skills.count == count + 1)
        try steer("fault", "crash")
        await library.look()
        try steer("fault", "")
        try await until { library.trouble == nil }

        let id = try #require(library.skills.first { $0.name == "pdf" }).id
        try steer("only", "set")
        try steer("delay", "50")
        try await until { !library.isLooking }
        library.press(.off, at: Library.Place(skill: id))
        let changing = try await pid()
        let looked = try runs("list")
        try write(".agents/skills/bug-report/SKILL.md", "---\nname: bug-report\ndescription: Edited meanwhile.\n---\n")
        await library.look()
        #expect(library.isBusy)
        #expect(try runs("list") == looked)
        try steer("delay", "")
        kill(changing, SIGTERM)
        try await until { library.skills.contains { $0.about == "Edited meanwhile." } && library.skill(id)?.all.state == .off }
    }

    private final class Heard {
        var paths: [String] = []
        var watch: Watch?
    }

    /// What macOS tells from now on at the paths that the program names. A count of looks could not tell what caused them: macOS may tell of an old change at any time.
    private func listen(_ program: Program) async throws -> Heard {
        let (heard, since) = (Heard(), Watch.now)
        let watch = Watch { heard.paths += $0 }
        #expect(watch.follow(try await program.list().content.watch, since: since))
        heard.watch = watch
        return heard
    }

    nonisolated private final class Told: @unchecked Sendable { var isTold = false }

    /// How often the program ran, with one command or with any. A look may come by itself whenever macOS tells of a file.
    func runs(_ command: String? = nil) throws -> Int {
        try String(contentsOf: home.appending(path: "standin/runs"), encoding: .utf8).split(separator: "\n").count { command == nil || $0 == command! }
    }

    /// Waits for what comes by itself. On a Mac where many programs write, macOS tells of a change late or never: of 25 files written in 25 s it named 8. So with `again` the change is made anew
    /// each second, as by a person who saves once more, until it is there.
    private func until(steps: Int = 3000, _ isSo: () -> Bool, again: () throws -> Void = {}, at place: SourceLocation = #_sourceLocation) async throws {
        for step in 0..<steps where !isSo() {
            if step % 5 == 0 { try again() }
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(isSo(), sourceLocation: place)
    }

    func write(_ path: String, _ words: String) throws {
        let file = home.appending(path: path)
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try words.write(to: file, atomically: true, encoding: .utf8)
    }

    func steer(_ name: String, _ words: String) throws {
        // Of the run that comes, not of one before it.
        try? FileManager.default.removeItem(at: home.appending(path: "standin/pid"))
        try write("standin/\(name)", words)
    }

    /// The process number of the run that waits now.
    func pid() async throws -> pid_t {
        let file = home.appending(path: "standin/pid")
        for _ in 0..<6000 {
            if let number = try? pid_t(String(contentsOf: file, encoding: .utf8).trimmingCharacters(in: .newlines)) { return number }
            try await Task.sleep(for: .milliseconds(10))
        }
        throw CocoaError(.fileNoSuchFile)
    }

    /// The first skill of this name, for one agent or for all.
    func place(_ name: String, _ agent: Agent.ID?) throws -> Library.Place {
        Library.Place(skill: try #require(library.skills.first { $0.name == name }).id, agent: agent)
    }

    func state(_ place: Library.Place) -> Want? {
        library.skill(place.skill)?.each.first { $0.agent == place.agent }?.state
    }

    /// What the window shows, which may be that nobody knows.
    private func shown(_ place: Library.Place) -> Library.Shown? {
        guard let skill = library.skill(place.skill) else { return nil }
        let one = skill.each.first { $0.agent == place.agent }
        return library.shown(one ?? skill.all, of: skill.id)
    }

    /// Waits until every press is answered.
    func settle(_ library: Library? = nil) async throws {
        let library = library ?? self.library
        for _ in 0..<9000 where library.isBusy && library.consent == nil { try await Task.sleep(for: .milliseconds(10)) }
    }
}

extension Library.Place {
    /// Of a switch.
    var skill: Skill.ID { if case .one(let skill, _) = self { skill } else { "" } }
    var agent: Agent.ID? { if case .one(_, let agent) = self { agent } else { nil } }
}
