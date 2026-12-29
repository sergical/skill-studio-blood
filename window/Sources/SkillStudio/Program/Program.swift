import Foundation
import Subprocess

/// The Blood program. Each question starts it once and reads one JSON answer, as `docs/json.md` describes it.
nonisolated struct Program: Sendable {
    var file: URL
    var environment: Environment = .inherit
    /// How long a command may take before it is asked to stop.
    var patience: Duration = .seconds(10)
    /// How long a change that was asked to stop may take to finish the edit it is making, and to answer.
    var grace: Duration = .seconds(10)

    /// The one inside this app, or the one a developer names.
    static var bundled: Program {
        let named = ProcessInfo.processInfo.environment["SKILL_STUDIO_PROGRAM"]
        return Program(file: named.map { URL(filePath: $0) } ?? Bundle.main.bundleURL.appending(path: "Contents/Helpers/skill-studio"))
    }

    func list() async throws(Trouble) -> Reply<SkillList> {
        try await ask(reading("list"))
    }

    func text(of skill: Skill.ID) async throws(Trouble) -> String {
        let reply: Reply<Page> = try await ask(reading("show", skill))
        guard let page = reply.content.skills.first(where: { $0.id == skill }) else { throw .unreadable }
        return page.text
    }

    /// Answers also when only a part was done. When this returns, the program has ended, so nothing can come late.
    func set(_ skill: Skill.ID, to want: Want, for agent: Agent.ID?) async throws(Trouble) -> Reply<Change> {
        try await ask(changing(["set", skill, want.rawValue] + (agent.map { ["--agent", $0] } ?? [])))
    }

    /// Takes one change back. Answers as `set` does.
    func undo(_ change: String) async throws(Trouble) -> Reply<Change> {
        try await ask(changing(["undo", change]))
    }

    /// What to run, and how it ends when it does not end by itself.
    private struct Command {
        var words: [String]
        var patience: Duration
        var ending: [TeardownStep]
    }

    /// It goes at once, with every program it started.
    private func reading(_ words: String...) -> Command {
        Command(
            words: words, patience: patience,
            ending: [.gracefulShutDown(toProcessGroup: true, allowedDurationToNextStep: .milliseconds(200))])
    }

    /// Only the program itself is asked to stop, because the edit it is making may need those it started. The package
    /// kills it after that, which is allowed: the next run settles what it left.
    private func changing(_ words: [String]) -> Command {
        Command(words: words, patience: patience, ending: [.gracefulShutDown(allowedDurationToNextStep: grace)])
    }

    @concurrent
    private func ask<Content: Decodable & Sendable>(_ command: Command) async throws(Trouble) -> Reply<Content> {
        let (output, number) = try await run(command)
        guard let answer = try? JSONDecoder().decode(Answer<Content>.self, from: Data(output)) else { throw .unreadable }
        if answer.form > Answer<Content>.knownForm { throw .newer }
        guard answer.command == command.words[0], answer.end.exit == number else { throw .unreadable }
        guard let content = answer.content else { throw .refused(answer.said) }
        return Reply(said: answer.said, undo: answer.undo, isPartial: answer.end == .partial, content: content)
    }

    /// Runs the program to its end. When patience runs out or the task is cancelled, it is ended as the command says.
    /// When this returns, nothing the program started in its process group is left either.
    private func run(_ command: Command) async throws(Trouble) -> (output: [UInt8], number: Int32) {
        var options = PlatformOptions()
        options.processGroupID = 0
        options.teardownSequence = command.ending
        let (begun, begin) = AsyncStream<Execution<NoInput, BytesOutput, StringOutput<UTF8>>>.makeStream()
        // Not by cancelling: that would drop the answer it gives when it is asked to stop.
        let watch = Task {
            guard let execution = await begun.first(where: { _ in true }) else { throw CancellationError() }
            try await Task.sleep(for: command.patience)
            await execution.teardown(using: command.ending)
        }
        let name = command.words[0]
        var group: pid_t?
        do {
            let ran = try await Subprocess.run(
                .path(.init(file.path)), arguments: .init(command.words + ["--json"]), environment: environment, platformOptions: options,
                input: .none, output: .bytes(limit: 1 << 26), error: .string(limit: 1 << 20)
            ) { execution in
                group = execution.processIdentifier.value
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
            Log.program.error("\(name, privacy: .public) did not run: \(error)")
            throw (error as? SubprocessError)?.code == .executableNotFound ? .missing : .crashed
        }
    }

    /// Kills what is left of a process group, and waits until it is gone. Nobody waits when the task is cancelled.
    private func clear(_ group: pid_t?) async {
        guard let group else { return }
        while kill(-group, SIGKILL) == 0, (try? await Task.sleep(for: .milliseconds(5))) != nil {}
    }
}

/// Why there is nothing to show for a question.
nonisolated enum Trouble: Error, Hashable, Sendable {
    /// The program understood, and nothing changed. The words are its own.
    case refused(String)
    case missing, crashed, silent, unreadable, newer

    /// Whether the program broke. What it did to the files is then not known.
    var isBroken: Bool {
        if case .refused = self { false } else { true }
    }

    var words: String {
        switch self {
        case .refused(let said): said
        case .missing: "The part that reads your skills is missing. Install Skill Studio again."
        case .crashed: "The part that reads your skills stopped by accident."
        case .silent: "The part that reads your skills did not answer in time."
        case .unreadable: "The part that reads your skills gave an answer that cannot be read."
        case .newer: "The part that reads your skills is newer than this window. Update Skill Studio."
        }
    }
}
