import Foundation
import Subprocess
import Synchronization

/// The Blood program. Each question starts it once and reads one JSON answer, as `docs/json.md` describes it.
nonisolated struct Program: Sendable {
    var file: URL
    var environment: Environment = .inherit
    /// How long the program may be silent before it is told to stop.
    var patience: Duration = .seconds(10)

    /// The one inside this app, or the one a developer names.
    static var bundled: Program {
        let named = ProcessInfo.processInfo.environment["SKILL_STUDIO_PROGRAM"]
        return Program(file: named.map { URL(filePath: $0) } ?? Bundle.main.bundleURL.appending(path: "Contents/Helpers/skill-studio"))
    }

    func list() async throws(Trouble) -> SkillList {
        try await ask(["list"], .reads).content
    }

    func text(of skill: Skill.ID) async throws(Trouble) -> String {
        let reply: Reply<SkillList> = try await ask(["show", skill], .reads)
        guard let text = reply.content.skills.first(where: { $0.id == skill })?.text else { throw .unreadable }
        return text
    }

    /// Answers also when only a part was done.
    func set(_ skill: Skill.ID, to want: Want, for agent: Agent.ID?) async throws(Trouble) -> Reply<Change> {
        try await ask(["set", skill, want.rawValue] + (agent.map { ["--agent", $0] } ?? []), .writes)
    }

    /// What a command does with the disk, and so how it may be ended.
    private enum Work {
        /// It goes at once, with every program it started.
        case reads
        /// It is asked to stop, and does so after the edit it is making. It is never killed.
        case writes

        var ending: [TeardownStep] {
            switch self {
            case .reads: [.gracefulShutDown(toProcessGroup: true, allowedDurationToNextStep: .milliseconds(200))]
            // The step after the last one is always a kill, so the last one never runs out.
            case .writes: [.gracefulShutDown(allowedDurationToNextStep: .seconds(365 * 24 * 3600))]
            }
        }
    }

    @concurrent
    private func ask<Content: Decodable & Sendable>(_ question: [String], _ work: Work) async throws(Trouble) -> Reply<Content> {
        let (output, number) = try await run(question + ["--json"], work)
        guard let answer = try? JSONDecoder().decode(Answer<Content>.self, from: Data(output)) else { throw .unreadable }
        if answer.form > Answer<Content>.knownForm { throw .newer }
        guard answer.command == question[0], answer.end.exit == number else { throw .unreadable }
        guard let content = answer.content else { throw .refused(answer.said) }
        return Reply(said: answer.said, undo: answer.undo, isPartial: answer.end == .partial, content: content)
    }

    private typealias Ran = (output: [UInt8], number: Int32)

    /// Runs the program to its end. When patience runs out or the task is cancelled, it is stopped as `work` says.
    private func run(_ arguments: [String], _ work: Work) async throws(Trouble) -> Ran {
        let (ends, end) = AsyncStream<Result<Ran, Trouble>>.makeStream()
        let running = Running()
        let task = Task { end.yield(await start(arguments, work, running)) }
        let stop: @Sendable () -> Void = {
            switch work {
            case .reads: task.cancel()
            // Not cancelled: that would drop the answer in which it tells what it did.
            case .writes: running.askToStop()
            }
        }
        let watch = Task {
            try await Task.sleep(for: patience)
            stop()
            // It may still answer now. If it does not stop either, it is left to itself, so that the next question can go.
            try await Task.sleep(for: patience)
            end.yield(.failure(.silent))
        }
        defer { watch.cancel() }
        if let first = await ends.first(where: { _ in true }) { return try first.get() }
        // Nobody waits for the answer any more.
        stop()
        throw .silent
    }

    private func start(_ arguments: [String], _ work: Work, _ running: Running) async -> Result<Ran, Trouble> {
        var options = PlatformOptions()
        options.processGroupID = 0
        options.teardownSequence = work.ending
        defer { running.ended() }
        do {
            let ran = try await Subprocess.run(
                .path(.init(file.path)), arguments: .init(arguments), environment: environment, platformOptions: options,
                input: .none, output: .bytes(limit: 1 << 26), error: .string(limit: 1 << 20)
            ) { execution in
                running.began(execution.processIdentifier.value)
            }
            if case .exited(let number) = ran.terminationStatus, (0...4).contains(number) { return .success((ran.standardOutput, number)) }
            if Task.isCancelled || running.isAsked { return .failure(.silent) }
            Log.program.error("\(arguments[0], privacy: .public) ended badly, \(ran.terminationStatus, privacy: .public): \(ran.standardError)")
            return .failure(.crashed)
        } catch {
            if Task.isCancelled { return .failure(.silent) }
            Log.program.error("\(arguments[0], privacy: .public) did not run: \(error)")
            return .failure((error as? SubprocessError)?.code == .executableNotFound ? .missing : .crashed)
        }
    }
}

/// A program while it runs, so that it can be asked to stop.
private nonisolated final class Running: Sendable {
    private let state = Mutex<(pid: pid_t?, isAsked: Bool)>((nil, false))

    var isAsked: Bool { state.withLock { $0.isAsked } }

    func began(_ pid: pid_t) { state.withLock { $0.pid = pid } }
    func ended() { state.withLock { $0.pid = nil } }

    func askToStop() {
        state.withLock {
            $0.isAsked = true
            if let pid = $0.pid { _ = kill(pid, SIGTERM) }
        }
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
