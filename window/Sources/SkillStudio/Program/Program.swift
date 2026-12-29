import Foundation

/// The Blood program. Each question starts it once and reads one JSON answer.
nonisolated struct Program: Sendable {
    var file: URL
    var environment = ProcessInfo.processInfo.environment
    /// How long to wait before a silent program is stopped.
    var patience: Duration = .seconds(10)

    /// The one inside this app, or the one a developer names.
    static var bundled: Program {
        let named = ProcessInfo.processInfo.environment["SKILL_STUDIO_PROGRAM"]
        return Program(file: named.map { URL(filePath: $0) } ?? Bundle.main.bundleURL.appending(path: "Contents/Helpers/skill-studio"))
    }

    func list() async throws(Trouble) -> SkillList {
        try await ask(["list"])
    }

    func text(of skill: Skill.ID) async throws(Trouble) -> String {
        let answer: SkillText = try await ask(["show", skill])
        return answer.text
    }

    func set(_ skill: Skill.ID, to want: Want, for agent: Agent.ID?) async throws(Trouble) -> [Skill] {
        let answer: ChangedSkills = try await ask(["set", skill, want.word] + (agent.map { ["--agent", $0] } ?? []))
        return answer.skills
    }

    @concurrent
    private func ask<Content: Decodable & Sendable>(_ question: [String]) async throws(Trouble) -> Content {
        let ran = try await run(question + ["--json"])
        let answer: Answer<Content>
        do {
            answer = try JSONDecoder().decode(Answer<Content>.self, from: ran.output)
        } catch {
            // A program that ended badly printed no whole answer, and then its end is the thing to report.
            throw ran.endedWell ? .unreadable : .crashed
        }
        if answer.form > Answer<Content>.knownForm { throw .newer }
        guard let content = answer.content else { throw .refused(answer.said) }
        return content
    }

    private struct Ran {
        var output: Data
        /// The exit numbers 0 to 4 are answers. Anything else is a crash.
        var endedWell: Bool
    }

    private func run(_ arguments: [String]) async throws(Trouble) -> Ran {
        let process = Process()
        let output = Pipe()
        let complaints = Pipe()
        process.executableURL = file
        process.arguments = arguments
        process.environment = environment
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = output
        process.standardError = complaints
        do { try process.run() } catch { throw .missing }

        let pid = process.processIdentifier
        let watch = Task {
            try await Task.sleep(for: patience)
            // The programs it started keep the pipes open, so they have to go too.
            if getpgid(pid) == pid { kill(-pid, SIGKILL) } else { kill(pid, SIGKILL) }
        }
        // Both pipes are read at once: a full one would stop the program.
        async let answer = output.fileHandleForReading.readAll()
        async let words = complaints.fileHandleForReading.readAll()
        let (data, trace) = await (answer, words)
        process.waitUntilExit()
        watch.cancel()
        if case .success = await watch.result { throw .silent }

        let endedWell = process.terminationReason == .exit && (0...4).contains(process.terminationStatus)
        if !endedWell { Log.program.error("\(arguments.first ?? "", privacy: .public) ended badly: \(String(decoding: trace, as: UTF8.self))") }
        return Ran(output: data, endedWell: endedWell)
    }
}

/// Why the program gave no answer that can be shown.
nonisolated enum Trouble: Error, Hashable, Sendable {
    /// It understood, and said no. The words are its own.
    case refused(String)
    case missing, crashed, silent, unreadable, newer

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

extension FileHandle {
    /// Reads to the end on a thread that may wait, which the threads of Swift's tasks may not.
    fileprivate nonisolated func readAll() async -> Data {
        await withCheckedContinuation { done in
            DispatchQueue.global(qos: .userInitiated).async {
                done.resume(returning: (try? self.readToEnd()) ?? Data())
            }
        }
    }
}
