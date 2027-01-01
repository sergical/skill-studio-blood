import Foundation
import Subprocess
import Synchronization

/// The Blood program. Each question starts it once and reads one JSON answer, as `docs/json.md` describes it.
nonisolated struct Program: Sendable {
    var file: URL
    var environment: Environment = .inherit
    /// The app requires permission on disk. A failed read or save can only narrow that further.
    var historyMode: String?
    /// Where it is started. The answer is about the skills of the whole Mac and those of this folder.
    var folder: String = Program.start
    /// Blood changes directory for this command alone. The login shell never starts in a picked repo.
    var repo: String?
    /// How long a command may take before it is asked to stop.
    var patience: Duration = .seconds(10)
    /// How long a change that was asked to stop may take to finish the edit it is making, and to answer.
    var grace: Duration = .seconds(10)
    /// Every command that runs now, of this program and all its copies.
    let runs = Runs()

    /// The one inside this app, or the one a developer names.
    static var bundled: Program {
        let named = ProcessInfo.processInfo.environment["SKILL_STUDIO_PROGRAM"]
        let home = ProcessInfo.processInfo.environment["HOME"] ?? start
        return Program(file: named.map { URL(filePath: $0) } ?? Bundle.main.bundleURL.appending(path: "Contents/Helpers/skill-studio"), historyMode: "ask", folder: home, repo: start == home ? nil : start)
    }

    /// The folder of the terminal that opened the app. The Dock opens it in `/`, which is nobody's: then it is the home.
    private static var start: String {
        let here = FileManager.default.currentDirectoryPath
        return here == "/" ? ProcessInfo.processInfo.environment["HOME"] ?? here : here
    }

    func inRepo(_ path: String?) -> Program {
        var copy = self
        copy.repo = path
        return copy
    }

    func repos() async throws(Trouble) -> Repos {
        let reply: Reply<Repos?> = try await inRepo(nil).ask(reading("repo"))
        guard let repos = reply.content else { throw .unreadable }
        return repos
    }

    func list() async throws(Trouble) -> Reply<SkillList> {
        let reply: Reply<SkillList?> = try await ask(reading("list"))
        guard let list = reply.content else { throw .unreadable }
        return Reply(said: reply.said, undo: nil, isPartial: reply.isPartial, content: list)
    }

    /// The skills that have a problem, by the program's own rule. It reads their scripts for it, so it is asked only for this.
    func withProblem() async throws(Trouble) -> Set<Skill.ID> {
        let reply: Reply<SkillList?> = try await ask(reading("list", "--problems"))
        guard let list = reply.content else { throw .unreadable }
        return Set(list.skills.map(\.id))
    }

    func show(_ skill: Skill.ID) async throws(Trouble) -> Pages {
        let reply: Reply<Pages?> = try await ask(reading("show", skill))
        guard let pages = reply.content else { throw .unreadable }
        return pages
    }

    /// How this copy of a skill and the one in the shared folder differ, line by line. Of that one, how all others differ from it.
    func compare(_ skill: Skill.ID) async throws(Trouble) -> String {
        struct Copies: Decodable, Sendable { var name: String }
        let reply: Reply<Copies?> = try await ask(reading("show", skill, "--diff"))
        return reply.said
    }

    /// Reads what is new in the agents' logs, all of them the first time, and that can be gigabytes. It writes only its own record, in one move at the end, so it
    /// can be killed at any moment.
    func uses() async throws(Trouble) -> Uses {
        var command = reading("uses")
        command.patience = .seconds(600)
        let reply: Reply<Uses?> = try await ask(command)
        guard let uses = reply.content else { throw .unreadable }
        return uses
    }

    /// Answers also when only a part was done. Without content it is done, and only a new list tells what holds now.
    /// When this returns, the program has ended, so nothing can come late.
    func set(_ skill: Skill.ID, to want: Want, for agent: Agent.ID?) async throws(Trouble) -> Reply<Change?> {
        try await take(Self.setting([skill], to: want, for: agent, here: false))
    }

    static func setting(_ skills: [Skill.ID], to want: Want, for agent: Agent.ID?, here: Bool) -> [String] {
        ["set"] + skills + [want.rawValue] + (agent.map { ["--agent", $0] } ?? []) + (here ? ["--here"] : [])
    }

    func preview(_ args: [String]) async throws(Trouble) -> Reply<Change?> {
        try await ask(reading(args + ["--preview"]))
    }

    /// The same for a command about one skill. What is refused is an answer too, since it can hold the ways out.
    func weigh(_ args: [String]) async throws(Trouble) -> Weighed {
        let answer: Answer<Change> = try await tell(reading(args + ["--preview"]))
        return Weighed(said: answer.said, next: answer.next, confirm: answer.confirm, isShared: answer.isShared)
    }

    /// What a source has, or with names what those hold in full. For a folder on this Mac `--preview` is what keeps it from being added.
    func offer(_ source: String, _ names: [String]) async throws(Trouble) -> Offered {
        let answer: Answer<Offer> = try await tell(reading(["add", source] + names + ["--preview"]))
        guard answer.end == .done || answer.end == .partial else { throw .refused(answer.said) }
        guard let offer = answer.content else { throw .unreadable }
        return Offered(said: answer.said, offer: offer, confirm: answer.confirm)
    }

    /// What skills.sh has for these words, or without any its most installed skills. Only the words go there, and only when a person asks.
    func find(_ words: String) async throws(Trouble) -> Finds {
        // A word that starts with `-` would be an option.
        let words = words.split(separator: " ").map { String($0.drop { $0 == "-" }) }.filter { !$0.isEmpty }
        let reply: Reply<Finds?> = try await ask(reading(["find"] + words + ["--limit", "50"]))
        guard let finds = reply.content else { throw .unreadable }
        return finds
    }

    /// Takes a change back or makes it again, in the words the program offers for it. Answers as `set` does.
    func take(_ args: [String], text: String? = nil) async throws(Trouble) -> Reply<Change?> {
        var command = changing(args)
        command.text = text
        return try await ask(command)
    }

    /// Copies skills into a new folder that is the person's own, and says what is in it.
    func export(_ skills: [String], to folder: String, here: Bool) async throws(Trouble) -> String {
        struct Pack: Decodable, Sendable { var folder: String }
        let reply: Reply<Pack?> = try await ask(changing(["export", folder] + skills + (here ? ["--here"] : [])))
        return reply.said
    }

    func sources() async throws(Trouble) -> SourceList {
        let reply: Reply<SourceList?> = try await ask(reading("sources"))
        guard let list = reply.content else { throw .unreadable }
        return list
    }

    /// Asks every source what it has now, with the person's own git and its logins.
    func newer() async throws(Trouble) -> Newer {
        let reply: Reply<Newer?> = try await ask(reading("outdated"))
        guard let newer = reply.content else { throw .unreadable }
        return newer
    }

    /// What needs the person.
    func problems() async throws(Trouble) -> [Problem] {
        let reply: Reply<Problems?> = try await ask(reading("look"))
        guard let told = reply.content else { throw .unreadable }
        return told.problems
    }

    /// Which skills are worth changing, by the uses counted last.
    func advice() async throws(Trouble) -> Reply<Advised> {
        let reply: Reply<Advised?> = try await ask(reading("advice"))
        guard let told = reply.content else { throw .unreadable }
        return Reply(said: reply.said, undo: nil, isPartial: reply.isPartial, content: told)
    }

    /// How much room an agent has for its list of skills. Refused, with the reason, for one without a limit that is known.
    func limit(of agent: Agent.ID) async throws(Trouble) -> Reply<Limit> {
        let reply: Reply<Limit?> = try await ask(reading("limit", agent))
        guard let limit = reply.content else { throw .unreadable }
        return Reply(said: reply.said, undo: nil, isPartial: reply.isPartial, next: reply.next, content: limit)
    }

    func settings() async throws(Trouble) -> AgentSettings {
        let reply: Reply<AgentSettings?> = try await ask(reading("agents", "settings"))
        guard let settings = reply.content else { throw .unreadable }
        return settings
    }

    func agents() async throws(Trouble) -> [Agent] {
        let reply: Reply<AgentNames?> = try await ask(reading("agents"))
        guard let names = reply.content else { throw .unreadable }
        return names.agents + names.hidden + names.absent
    }

    /// The newest changes, and every older one that did not finish.
    func history(limit: Int) async throws(Trouble) -> [Past] {
        let reply: Reply<Pasts?> = try await ask(reading("history", "--limit", "\(limit)"))
        guard let pasts = reply.content else { throw .unreadable }
        return pasts.changes
    }

    /// This program with everything in its environment that a new terminal window of the person has. An app opened from the
    /// Dock has almost nothing of it: not where the person moved an agent's folder, nor where `git` and `claude` are. All of
    /// it is taken, so that no list of names stands here beside the one in `core/agents`. Nothing when the shell fails or
    /// takes too long.
    @concurrent
    func inTerminal(of shell: String, patience: Duration) async -> Program? {
        var (asked, told) = (self, self)
        asked.file = URL(filePath: shell)
        // Its files may print a greeting, so the answer stands between two marks. A name that starts with "-" makes every
        // kind of shell a login shell.
        let mark = "--- skill studio ---"
        // Killed at once when its time is over. Asked to stop, it would only drop the command it waits for and go on, and what
        // that one would have set would be missing without a word.
        let command = Command(
            name: "-" + asked.file.lastPathComponent, words: ["-i", "-c", "/bin/echo '\(mark)'; /usr/bin/env -0; /bin/echo '\(mark)'"],
            patience: patience, ending: [])
        guard let (output, _) = try? await asked.run(command) else { return nil }
        let parts = String(decoding: output, as: UTF8.self).components(separatedBy: mark + "\n")
        guard parts.count == 3 else { return nil }
        var variables: [Environment.Key: String] = [:]
        for line in parts[1].split(separator: "\0") {
            guard let equals = line.firstIndex(of: "=") else { continue }
            variables[.init(stringLiteral: String(line[..<equals]))] = String(line[line.index(after: equals)...])
        }
        told.environment = .custom(variables)
        return told
    }

    /// What to run, and how it ends when it does not end by itself.
    private struct Command {
        /// What the program is told that it is called, if not by its file.
        var name: String?
        var words: [String]
        var patience: Duration
        var ending: [TeardownStep]
        var isChange = false
        /// What it reads on its standard input.
        var text: String?
    }

    /// It goes at once, with every program it started.
    private func reading(_ words: String...) -> Command { reading(words) }
    private func reading(_ words: [String]) -> Command {
        Command(
            words: words, patience: time(for: words),
            ending: [.gracefulShutDown(toProcessGroup: true, allowedDurationToNextStep: .milliseconds(200))])
    }

    /// Only the program itself is asked to stop, because the edit it is making may need those it started. The package
    /// kills it after that, which is allowed: the next run settles what it left.
    private func changing(_ words: [String]) -> Command {
        Command(words: words, patience: time(for: words), ending: [.gracefulShutDown(allowedDurationToNextStep: grace)], isChange: true)
    }

    /// Those that ask a source first wait for the network and for git, and one that connects an agent for up to three commands of that agent, of a minute each.
    private func time(for words: [String]) -> Duration { words.starts(with: ["agents", "connect"]) ? max(patience, .seconds(200)) : ["add", "update", "outdated", "find"].contains(words[0]) ? max(patience, .seconds(180)) : patience }

    @concurrent
    private func ask<Content: Decodable & Sendable>(_ asked: Command) async throws(Trouble) -> Reply<Content?> {
        let answer: Answer<Content> = try await tell(asked)
        guard answer.end == .done || answer.end == .partial else { throw answer.isShared ? .shared(answer.said) : .refused(answer.said) }
        return Reply(said: answer.said, undo: answer.undo, isPartial: answer.end == .partial, next: answer.next, isShared: answer.isShared, content: answer.content)
    }

    @concurrent
    private func tell<Content: Decodable & Sendable>(_ asked: Command) async throws(Trouble) -> Answer<Content> {
        var command = asked
        if let repo { command.words += ["--repo", repo] }
        command.words.append("--json")
        var program = self
        if let historyMode { program.environment = environment.updating(["SKILL_STUDIO_HISTORY": historyMode]) }
        let (output, number) = try await program.run(command)
        guard let answer = try? JSONDecoder().decode(Answer<Content>.self, from: Data(output)) else { throw .unreadable }
        if answer.form > Answer<Content>.knownForm { throw .newer }
        guard answer.command == command.words[0], answer.end.exit == number else { throw .unreadable }
        return answer
    }

    /// Runs the program to its end. When patience runs out or the task is cancelled, it is ended as the command says.
    /// When this returns, nothing the program started in its process group is left either.
    private func run(_ command: Command) async throws(Trouble) -> (output: [UInt8], number: Int32) {
        if let text = command.text { try await run(command, input: .string(text)) } else { try await run(command, input: .none) }
    }

    private func run<Input: InputProtocol & Sendable>(_ command: Command, input: Input) async throws(Trouble) -> (output: [UInt8], number: Int32) {
        if Task.isCancelled, !command.isChange { throw .silent }
        guard runs.begin() else { throw .silent }
        var options = PlatformOptions()
        // A group of its own, away from the terminal: a shell that thinks it is used by a person would take that over.
        options.createSession = true
        options.teardownSequence = command.ending
        let (begun, begin) = AsyncStream<Execution<Input, BytesOutput, StringOutput<UTF8>>>.makeStream()
        // Not by cancelling: that would drop the answer it gives when it is asked to stop.
        let watch = Task {
            guard let execution = await begun.first(where: { _ in true }) else { throw CancellationError() }
            try await Task.sleep(for: command.patience)
            await execution.teardown(using: command.ending)
        }
        let name = command.words[0]
        var group: pid_t?
        defer { runs.ended(group) }
        do {
            let ran = try await Subprocess.run(
                .path(.init(file.path)), arguments: .init(executablePathOverride: command.name, remainingValues: command.words),
                environment: environment, workingDirectory: .init(folder), platformOptions: options,
                input: input, output: .bytes(limit: 1 << 26), error: .string(limit: 1 << 20)
            ) { execution in
                group = execution.processIdentifier.value
                if !command.isChange { runs.reads(execution.processIdentifier.value) }
                begin.yield(execution)
            }
            watch.cancel()
            await clear(group)
            if case .exited(let number) = ran.terminationStatus, (0...4).contains(number) { return (ran.standardOutput, number) }
            if case .success = await watch.result { throw Trouble.silent }
            if Task.isCancelled { throw Trouble.silent }
            Log.program.error("\(name, privacy: .public) ended badly, \(ran.terminationStatus, privacy: .public): \(ran.standardError)")
            throw Trouble.crashed
        } catch let trouble as Trouble {
            throw trouble
        } catch {
            watch.cancel()
            await clear(group)
            if Task.isCancelled { throw .silent }
            // What kind of error it was, and nothing with a path in it.
            let kind = (error as? SubprocessError).map { "\($0.code), \($0.underlyingError.map { "\($0)" } ?? "no reason")" } ?? "\(type(of: error))"
            Log.program.error("\(name, privacy: .public) did not run: \(kind, privacy: .public)")
            throw (error as? SubprocessError)?.code == .executableNotFound ? .missing : .crashed
        }
    }

    /// Kills what is left of a process group, and waits until it is gone. Nobody waits when the task is cancelled.
    private func clear(_ group: pid_t?) async {
        guard let group else { return }
        while kill(-group, SIGKILL) == 0, (try? await Task.sleep(for: .milliseconds(5))) != nil {}
    }
}

/// What the app started and what has not ended yet, so that nothing of it outlives the app.
nonisolated final class Runs: Sendable {
    private struct State {
        var isStopped = false
        var count = 0
        /// The process groups that only read.
        var readers: Set<pid_t> = []
    }

    private let state = Mutex(State())

    /// Whether another one may start.
    func begin() -> Bool {
        state.withLock {
            if !$0.isStopped { $0.count += 1 }
            return !$0.isStopped
        }
    }

    func reads(_ group: pid_t) {
        state.withLock {
            $0.readers.insert(group)
            if $0.isStopped { kill(-group, SIGKILL) }
        }
    }

    func ended(_ group: pid_t?) {
        state.withLock {
            $0.count -= 1
            if let group { $0.readers.remove(group) }
        }
    }

    /// Starts nothing any more and kills what only reads. A change goes on to its end. Answers whether nothing runs now.
    func stop() -> Bool {
        state.withLock {
            $0.isStopped = true
            for group in $0.readers { kill(-group, SIGKILL) }
            return $0.count == 0
        }
    }

    /// Returns when nothing runs.
    func stopped() async {
        while state.withLock({ $0.count > 0 }), (try? await Task.sleep(for: .milliseconds(5))) != nil {}
    }
}

/// Why there is nothing to show for a question.
nonisolated enum Trouble: Error, Hashable, Sendable {
    /// Nothing changed. The words, almost always the program's own, say why.
    case refused(String)
    /// Nothing changed yet: the person has to allow a change of settings that other people get from Git.
    case shared(String)
    case missing, crashed, silent, unreadable, newer

    /// Whether the program broke. What it did to the files is then not known.
    var isBroken: Bool {
        switch self {
        case .refused, .shared: false
        default: true
        }
    }

    var words: String {
        switch self {
        case .refused(let said), .shared(let said): said
        case .missing: "The part that reads your skills is missing. Install Skill Studio again."
        case .crashed: "The part that reads your skills stopped by accident."
        case .silent: "The part that reads your skills did not answer in time."
        case .unreadable: "The part that reads your skills gave an answer that cannot be read."
        case .newer: "The part that reads your skills is newer than this window. Update Skill Studio."
        }
    }
}
