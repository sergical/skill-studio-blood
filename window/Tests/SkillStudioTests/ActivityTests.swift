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
        browser.shelf = .changes
        await browser.start()
        let activity = browser.activity
        browser.shelf = .activity
        await browser.count()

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
            let its = told.filter { ($0["at"] as? String ?? "").hasPrefix(busy) }
            func number(by name: (Substring, [String: Any]) -> String?) -> [String: Int] {
                Dictionary(its.map { (name(($0["at"] as? String ?? "").dropFirst(11).prefix(2), $0) ?? "", 1) }, uniquingKeysWith: +)
            }
            let hours = activity.tally.hours.enumerated().filter { $0.element > 0 }.map { ($0.offset < 10 ? "0\($0.offset)" : "\($0.offset)", $0.element) }
            #expect(Dictionary(uniqueKeysWithValues: hours) == number { hour, _ in String(hour) })
            #expect(Dictionary(uniqueKeysWithValues: activity.tally.skills.map { ($0.id, $0.found) }) == number { _, row in row["skill"] as? String })
            #expect(Dictionary(uniqueKeysWithValues: activity.tally.places.map { ($0.id, $0.found) }) == number { _, row in row["repo"] as? String ?? row["folder"] as? String })
        }

        let its = rows.filter { $0["agent"] as? String == "codex" }
        let sessions = try #require(activity.sessionsByAgent["codex"])
        #expect(sessions.count == 8 && sessions[0].id == its[0]["session"] as? String)
        for session in sessions { #expect(Set(session.skills) == Set(its.filter { $0["session"] as? String == session.id }.compactMap { $0["skill"] as? String })) }

        activity.lens = .init(agent: "grok")
        #expect(activity.month.days.allSatisfy { $0.words == nil })
        #expect(activity.unheard.map { $0.name } == ["Grok Build"])
    }

    @Test func `the first start counts by itself, a count that fails keeps the numbers, and a day before the known history is not empty`() async throws {
        try FileManager.default.removeItem(at: home.appending(path: ".agents/skill-studio-blood/uses"))
        let browser = Browser(library: library)
        browser.shelf = .changes
        let activity = browser.activity
        await browser.library.look()
        #expect(!activity.isOffered)
        try steer("fault", "crash")
        await browser.count()
        #expect(activity.isOffered && activity.trouble == .crashed)
        try steer("fault", "")
        await browser.start()
        #expect(activity.hasSomething && activity.trouble == nil)
        let month = activity.month
        #expect(month.tally(of: nil).found == 3)

        browser.shelf = .activity
        let ran = try runs("uses")
        // Look Again, twice while a count runs, starts one more after it.
        try steer("delay", "0.5")
        async let first: Void = browser.count()
        try await Task.sleep(for: .milliseconds(100))
        async let second: Void = browser.count()
        async let third: Void = browser.count()
        _ = await (first, second, third)
        #expect(try runs("uses") == ran + 2)
        try steer("delay", "")

        try steer("fault", "crash")
        await browser.count()
        #expect(activity.trouble == .crashed)
        #expect(activity.month == month)

        try steer("fault", "later")
        await browser.count()
        #expect(activity.trouble == nil)
        #expect(activity.month.days.map { $0.isWhole } == [Bool](repeating: false, count: 24) + [Bool](repeating: true, count: 6))
        #expect(activity.month.days[0].words == nil)
        #expect(activity.month.days[29].words == "0")
    }
}

/// The rules of the calendar, on made-up answers.
struct MonthTests {
    /// An agent, the day since when it is known, and whether it may have more.
    private typealias Known = (id: String, since: String?, mayHaveMore: Bool)

    /// `uses` from December 1 to 30, with this many uses by Claude Code on each day that is named.
    private func told(_ agents: [Known], _ found: [Int: Int] = [:]) throws -> Uses {
        let uses = found.flatMap { day, number in (0..<number).map { _ in use(day < 10 ? "0\(day)" : "\(day)") } }
        let answer: [String: Any] = [
            "from": "2026-12-01", "to": "2026-12-30", "counted": "2026-12-30T09:15:00+01:00", "uses": uses, "unread": [Any](),
            "agents": agents.map { ["id": $0.id, "name": $0.id, "since": $0.since ?? NSNull(), "why": $0.since == nil ? "it says why." : NSNull(), "may_have_more": $0.mayHaveMore] as [String: Any] },
        ]
        return try JSONDecoder().decode(Uses.self, from: JSONSerialization.data(withJSONObject: answer))
    }

    private func use(_ day: String) -> [String: Any] {
        ["skill": "pdf", "agent": "claude", "session": "s", "folder": NSNull(), "repo": NSNull(), "at": "2026-12-\(day)T09:15:00+01:00", "kinds": ["typed"]]
    }

    @Test func `an agent that left no history takes nothing from the numbers, and one whose history cannot be read makes none of them whole`() throws {
        let codex: Known = ("codex", "2026-11-01", false)
        let absent = Month(try told([codex, ("claude", nil, false)]), .init())
        #expect(absent.days.allSatisfy { $0.words == "0" })
        let closed = Month(try told([codex, ("claude", nil, true)], [3: 2]), .init())
        #expect(closed.days.allSatisfy { $0.words == ($0.id == "2026-12-03" ? "2+" : nil) })
    }

    @Test func `a day is compared to five others that are whole and over, and one that is not whole has at least so many times as many`() throws {
        let found = [1: 9, 2: 9, 10: 15, 21: 2, 22: 2, 23: 2, 24: 2, 25: 2, 26: 1, 30: 2]
        func words(_ day: String, since: String, _ found: [Int: Int]) throws -> String? {
            let month = Month(try told([("claude", since, false)], found), .init())
            return month.comparison(of: try #require(month.days.first { $0.id == "2026-12-\(day)" }))
        }
        #expect(try words("10", since: "2026-11-01", found) == "7.5 times a usual day")
        #expect(try words("10", since: "2026-12-21", found) == "At least 7.5 times a usual day")
        #expect(try words("26", since: "2026-12-21", found) == "Quieter than a usual day")
        // Today is not over, and four whole days are left without the 26th.
        #expect(try words("30", since: "2026-12-21", found) == nil)
        #expect(try words("10", since: "2026-12-23", found) == nil)
    }

    @Test func `a skill opens the copy that the agent which used it loads, of the repo it was used in`() throws {
        func copy(_ id: String, _ repo: String?, _ agents: [String]) -> [String: Any] {
            let each = ["claude", "codex"].map { ["agent": $0, "loads": agents.contains($0), "refuses": false, "can": [String]()] as [String: Any] }
            return ["id": id, "name": "pdf", "about": "", "folder": id, "path": id, "repo": repo ?? NSNull(), "all": ["can": [String]()], "each": each]
        }
        let skills = try JSONDecoder().decode([Skill].self, from: JSONSerialization.data(withJSONObject: [
            copy("of claude", nil, ["claude"]), copy("of codex", nil, ["codex"]), copy("of the shop", "/src/shop", ["codex", "pi"]),
        ]))
        func opened(_ agent: String, in place: String?) -> String? { Month.SkillRow(id: "pdf", found: 1, by: [.init(agent: agent, place: place)]).copy(in: skills) }
        #expect(opened("claude", in: "/src/shop") == "of claude")
        #expect(opened("codex", in: "/src/notes") == "of codex")
        #expect(opened("codex", in: "/src/shop") == "of the shop")
        #expect(opened("pi", in: "/src/notes") == nil)
        #expect(opened("grok", in: nil) == nil)
    }
}
