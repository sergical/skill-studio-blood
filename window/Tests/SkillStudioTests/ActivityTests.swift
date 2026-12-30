import Foundation
import Subprocess
import Testing

@testable import SkillStudio

/// The calendar of uses, against the real program on a home with a month of made-up sessions.
extension LibraryTests {
    /// The rows of `uses --json`, read without the window's own types.
    private func rows() async throws -> [[String: Any]] {
        let ran = try await Subprocess.run(
            .path(.init(program.file.path)), arguments: ["uses", "--json"], environment: program.environment, workingDirectory: .init(home.path), output: .bytes(limit: 1 << 24))
        let answer = try JSONSerialization.jsonObject(with: Data(ran.standardOutput)) as? [String: Any]
        return try #require((answer?["data"] as? [String: Any])?["uses"] as? [[String: Any]])
    }

    private func addHistory() async throws {
        let script = URL(filePath: #filePath).appending(path: "../../../checks/history.py").standardizedFileURL
        let made = try await Subprocess.run(.path("/usr/bin/python3"), arguments: [script.path, home.path, "300"], output: .discarded, error: .string(limit: 1 << 16))
        try #require(made.terminationStatus.isSuccess, "\(made.standardError)")
    }

    @Test func `each day of the calendar has the number that uses tells, for all and for each agent and start, and an agent without history has none`() async throws {
        try await addHistory()
        let browser = Browser(library: library)
        await browser.start()
        #expect(browser.activity.told == nil)
        let activity = browser.activity
        browser.shelf = .activity
        await browser.recount()

        let rows = try await rows()
        #expect(rows.count > 200)
        #expect(activity.month.days.count == 30)
        for lens in [Month.Lens(), .init(agent: "codex"), .init(agent: "claude", kind: .typed), .init(kind: .read)] {
            activity.lens = lens
            let told = rows.filter { row in
                (lens.agent == nil || row["agent"] as? String == lens.agent) && (lens.kind == nil || (row["kinds"] as? [String])?.contains(lens.kind!.rawValue) == true)
            }
            let days = Dictionary(grouping: told) { String(($0["at"] as? String ?? "").prefix(10)) }.mapValues(\.count)
            #expect(!days.isEmpty)
            #expect(Dictionary(uniqueKeysWithValues: activity.month.days.filter { $0.found > 0 }.map { ($0.id, $0.found) }) == days)
            #expect(activity.month.days.allSatisfy { $0.isWhole })
            let busy = try #require(days.max { $0.value < $1.value }).key
            activity.day = busy
            #expect(activity.tally.hours.reduce(0) { $0 + $1 } == days[busy])
            #expect(activity.tally.skills.reduce(0) { $0 + $1.found } == days[busy])
            #expect(activity.tally.places.reduce(0) { $0 + $1.found } == days[busy])
        }

        activity.lens = .init(agent: "cursor")
        #expect(activity.month.days.allSatisfy { $0.words == nil })
        #expect(activity.unheard.map { $0.name } == ["Cursor"])
    }

    @Test func `the first start counts by itself, a count that fails keeps the numbers, and a day before the known history is not empty`() async throws {
        try FileManager.default.removeItem(at: home.appending(path: ".agents/skill-studio-blood/uses"))
        let browser = Browser(library: library)
        let activity = browser.activity
        await browser.library.look()
        #expect(!activity.hasSomething)
        await browser.start()
        #expect(activity.hasSomething)
        let month = activity.month
        #expect(month.tally(of: nil).found == 3)
        // Nothing is counted while nobody sees it.
        let ran = try runs()
        await browser.recount()
        #expect(try runs() == ran)

        browser.shelf = .activity
        try steer("fault", "crash")
        await browser.recount()
        #expect(activity.trouble == .crashed)
        #expect(activity.month == month)

        try steer("fault", "later")
        await browser.recount()
        #expect(activity.trouble == nil)
        #expect(activity.month.days.map { $0.isWhole } == [Bool](repeating: false, count: 24) + [Bool](repeating: true, count: 6))
        #expect(activity.month.days[0].words == nil)
        #expect(activity.month.days[29].words == "0")
    }
}
