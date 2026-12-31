import Foundation
import Subprocess
import Testing

@testable import SkillStudio

/// Home, against the real program on a home that has something of everything.
extension LibraryTests {
    /// What the program answers, read without the window's own types.
    private func told(_ words: String...) async throws -> [String: Any] {
        try #require(try await answer(words)["data"] as? [String: Any])
    }

    func answer(_ words: [String], in folder: String? = nil) async throws -> [String: Any] {
        let ran = try await Subprocess.run(
            .path(.init(program.file.path)), arguments: .init(words + ["--json"]), environment: program.environment, workingDirectory: .init(folder ?? home.path), output: .bytes(limit: 1 << 24))
        return try #require(try JSONSerialization.jsonObject(with: Data(ran.standardOutput)) as? [String: Any])
    }

    func addNeeds() async throws {
        let real = try #require(ProcessInfo.processInfo.environment["REAL_PROGRAM"])
        for (script, last) in [("history.py", "300"), ("needs.py", real)] {
            let file = URL(filePath: #filePath).appending(path: "../../../checks/\(script)").standardizedFileURL
            let made = try await Subprocess.run(.path("/usr/bin/python3"), arguments: [file.path, home.path, last], output: .discarded, error: .string(limit: 1 << 16))
            try #require(made.terminationStatus.isSuccess, "\(made.standardError)")
        }
    }

    @Test func `every name and number on Home is that of look, advice, uses, limit and list`() async throws {
        try await addNeeds()
        // One that only an agent may start, and two of one name whose author's words come into the program's reason.
        try write(".agents/skills/house-style/SKILL.md", "---\nname: house-style\ndescription: How we write.\nuser-invocable: false\n---\nWrite so.\n")
        for folder in ["odd-header", "odd-header-2"] { try write(".agents/skills/\(folder)/SKILL.md", "---\nname: odd-header\ndescription: Has a header of its own.\nExample-Header: harmless: value\n---\nHi.\n") }
        let browser = Browser(library: library)
        await browser.start()
        let home = browser.home!

        let (look, list) = (try await told("look"), try await told("list"))
        let problems = try #require(look["problems"] as? [[String: Any]])
        let kinds = problems.compactMap { $0["kind"] as? String }
        #expect(kinds == ["refused", "refused", "refused", "refused", "refused", "refused", "copies", "link", "script", "list"])
        func line(_ problem: Problem) -> [String] { [problem.say, problem.why, problem.name ?? ""] + problem.at + problem.next.flatMap { [$0.say] + $0.args } }
        #expect(home.problems.map(line) == problems.map { row in
            [row["say"], row["why"], row["name"] ?? ""].map { $0 as? String ?? "" } + (row["at"] as? [String] ?? [])
                + (row["next"] as? [[String: Any]] ?? []).flatMap { [$0["say"] as? String ?? ""] + ($0["args"] as? [String] ?? []) }
        })
        // Five cannot be loaded by pi alone, so they are one row, and a command each, also in the menu.
        #expect(home.needs.count == problems.count - 4)
        let same = try #require(home.needs.first { if case .need(let its) = $0 { its.count == 5 } else { false } })
        #expect(same.ways.isEmpty && Set(same.offers.map(\.way.args)).count == 5)
        #expect(same.offers.contains { $0.title == "Mend meeting-notes" && $0.way.args.last?.hasSuffix("/.agents/skills/meeting-notes") == true })

        let advice = try #require(try await told("advice")["advice"] as? [[String: Any]])
        #expect(advice.contains { $0["name"] as? String == "expense-report" })
        #expect(home.advised?.advice.map { [$0.name, $0.why, $0.next.say] + $0.next.args } == advice.map { row in
            let next = row["next"] as? [String: Any]
            return [row["name"], row["why"], next?["say"]].map { $0 as? String ?? "" } + (next?["args"] as? [String] ?? [])
        })

        let uses = try #require(try await told("uses")["uses"] as? [[String: Any]])
        let bySkill = Dictionary(uses.map { ($0["skill"] as? String ?? "", 1) }, uniquingKeysWith: +)
        #expect(Dictionary(uniqueKeysWithValues: browser.activity.whole.skills.map { ($0.id, $0.found) }) == bySkill)
        #expect(browser.activity.whole.skills.first?.found == bySkill.values.max())
        let byAgent = Dictionary(uses.map { ($0["agent"] as? String ?? "", 1) }, uniquingKeysWith: +)
        #expect(browser.activity.byAgent == byAgent.mapValues { $0.formatted() })

        // Only these two have a limit that is known.
        for agent in ["claude", "codex"] {
            let given = try await told("limit", agent)["list"] as? [String: Any]
            func number(_ key: String) -> Int { given?[key] as? Int ?? 0 }
            #expect(home.full.contains(agent) == (number("cut") + number("missing") + number("by_name") - number("not_by_limit") > 0))
        }
        #expect(home.full == ["claude"])

        let rows = try #require(list["skills"] as? [[String: Any]]).map { $0["each"] as? [[String: Any]] ?? [] }
        for row in try #require(look["agents"] as? [[String: Any]]) {
            let agent = try #require(row["id"] as? String)
            let its = rows.compactMap { $0.first { $0["agent"] as? String == agent } }.filter { $0["loads"] as? Bool == true }
            #expect(browser.count(on: .agent(agent)) == its.count)
            #expect(browser.automatic(for: agent) == row["auto"] as? Int)
        }

        #expect(rows.contains { $0.contains { $0["state"] as? String == "agent-only" } })

        // What is copied tells what the program said, and what the author of the skill wrote only in quotes.
        let prompt = try #require(home.needs.lazy.compactMap(\.prompt).first { $0.contains("meeting-notes") })
        #expect(prompt.contains("Cannot be loaded by pi") && prompt.contains("skill-studio show meeting-notes"))
        #expect(!prompt.contains("transcript"))
        let odd = try #require(home.needs.first { $0.offers.contains { $0.names == ["odd-header"] } })
        #expect(Set(odd.offers.map(\.title)).isSuperset(of: ["Mend odd-header in ~/.agents/skills/odd-header", "Mend odd-header in ~/.agents/skills/odd-header-2"]))
        let reasons = try #require(odd.prompt).split(separator: "\n").filter { $0.contains("Example-Header") }
        #expect(!reasons.isEmpty && reasons.allSatisfy { $0.hasPrefix("Skill Studio reports: \"") && $0.hasSuffix("\"") && $0.count { $0 == "\"" } == 2 })
    }

    @Test func `the button of an advice does what its command does, and one Undo brings the files back`() async throws {
        try await addNeeds()
        let settings = home.appending(path: ".claude/settings.json")
        let before = try Data(contentsOf: settings)
        let browser = Browser(library: library)
        await browser.start()
        let advice = try #require(browser.home.advice.first { $0.names == ["expense-report"] })
        let done = try await program.take(advice.ways[0].args)
        let after = try Data(contentsOf: settings)
        _ = try await program.take(["undo", #require(done.undo)])
        #expect(try Data(contentsOf: settings) == before && after != before)
        await library.look()
        await browser.reread()

        browser.home.take(advice.ways[0], of: advice, about: advice.names)
        try await settle()
        #expect(try Data(contentsOf: settings) == after)
        #expect(library.note?.words == "Turned off expense-report")
        // The row is from before, until it is read again.
        #expect(browser.home.rests(advice))
        await browser.reread()
        #expect(!browser.home.advice.contains { $0.id == advice.id } && !browser.home.rests(advice))

        browser.shelf = .all
        browser.undo()
        try await settle()
        #expect(try Data(contentsOf: settings) == before)
        #expect(browser.shelf == .all && browser.library.unseen?.words == "Taken back: Turned off expense-report")
        browser.showUnseen()
        #expect(browser.shelf == .home)
        await browser.reread()
        #expect(browser.home.advice.contains { $0.id == advice.id })
    }

    @Test func `a home without problems has nothing on Home, and one without a skill says so`() async throws {
        let mac = home.appending(path: "another")
        let skill = mac.appending(path: ".claude/skills/notes")
        try FileManager.default.createDirectory(at: skill, withIntermediateDirectories: true)
        try "---\nname: notes\ndescription: Keeps notes.\n---\nKeep them.\n".write(to: skill.appending(path: "SKILL.md"), atomically: true, encoding: .utf8)
        var other = program
        other.file = URL(filePath: try #require(ProcessInfo.processInfo.environment["REAL_PROGRAM"]))
        (other.environment, other.folder) = (.custom(["HOME": mac.path, "PATH": "/usr/bin:/bin"]), mac.path)
        let browser = Browser(library: Library(program: other))
        await browser.start()
        #expect(browser.home.hasRead && browser.home.needs.isEmpty && browser.home.advice.isEmpty && browser.home.trouble == nil)
        #expect(!browser.isEmpty)
        try FileManager.default.removeItem(at: skill)
        await browser.library.look()
        await browser.reread()
        #expect(browser.isEmpty)
    }

    /// A session of Claude Code in which the agent used the skill.
    func use(_ skill: String, in session: String) throws {
        try write(".claude/projects/new/\(session).jsonl", #"{"type":"assistant","sessionId":"\#(session)","cwd":"\#(home.path)","timestamp":"\#(Date.now.ISO8601Format())","message":{"content":[{"type":"tool_use","id":"t","name":"Skill","input":{"skill":"\#(skill)"}}]}}"# + "\n")
    }

    @Test func `Look Again counts a new session, on Home and at a skill`() async throws {
        try await addNeeds()
        let browser = Browser(library: library)
        await browser.start()
        for (n, shelf) in [Browser.Shelf.home, .all].enumerated() {
            browser.shelf = shelf
            let before = try #require(browser.activity.whole.skills.first { $0.id == "pdf" }).found
            try use("pdf", in: "new\(n)")
            await browser.lookAgain()
            #expect(browser.activity.whole.skills.first { $0.id == "pdf" }?.found == before + 1)
        }
    }

    @Test func `leaving Home stops what runs for it alone, and starts nothing`() async throws {
        try await addNeeds()
        let browser = Browser(library: library)
        await browser.start()
        let home = browser.home!
        for (command, delay) in [("look", "20"), ("uses", "5")] {
            browser.shelf = .changes
            try steer("only", command)
            try steer("delay", delay)
            let (ran, after) = (try runs(command), try runs("advice"))
            browser.shelf = .home
            async let count: Void = command == "uses" ? browser.count() : ()
            let reading = Task { await home.read() }
            let asked = try await pid()
            #expect(try runs(command) == ran + 1)
            browser.shelf = .changes
            await reading.value
            // The count goes on, as others need it too.
            #expect((kill(asked, 0) == 0) == (command == "uses"))
            await count
            #expect(try runs("advice") == after)
            #expect(home.trouble == nil && browser.activity.trouble == nil)
        }
        try steer("delay", "")
        browser.shelf = .home
        await browser.readAnew()
        #expect(!home.isAdviceResting && !home.needs.isEmpty)
    }

    @Test func `the page of an agent has the numbers of limit, uses and look, and asks for nothing beside the page of a skill`() async throws {
        try await addNeeds()
        let browser = Browser(library: library)
        await browser.start()
        let home = browser.home!
        let uses = try #require(try await told("uses")["uses"] as? [[String: Any]])
        let problems = try #require(try await told("look")["problems"] as? [[String: Any]])
        // One whose list had no room, one whose list is not here, one without a limit, and one without a history.
        for agent in ["claude", "codex", "pi", "cursor"] {
            browser.shelf = .agent(agent)
            #expect(browser.chosen == nil && home.room(of: agent) == nil)
            await browser.reread()
            let answer = try await answer(["limit", agent])
            let room = try #require(home.room(of: agent))
            #expect(room.said == answer["said"] as? String)
            #expect(room.next.map(\.args) == (answer["next"] as? [[String: Any]])?.map { $0["args"] as? [String] ?? [] })
            let (data, list) = (answer["data"] as? [String: Any], (answer["data"] as? [String: Any])?["list"] as? [String: Any])
            #expect((room.limit != nil) == ["claude", "codex"].contains(agent))
            #expect(room.limit?.room == data?["room"] as? String && room.limit?.takes == data?["takes"] as? Int && room.limit?.costs == data?["costs"] as? Int)
            #expect(room.limit?.longest.map { [$0.name, "\($0.size)"] } == (data?["longest"] as? [[String: Any]])?.map { [$0["name"] as? String ?? "", "\($0["size"] as? Int ?? 0)"] })
            let given = room.limit?.list
            #expect((given != nil) == (agent == "claude"))
            #expect([given?.skills, given?.whole, given?.cut, given?.capped, given?.byName, given?.notByLimit, given?.missing, given?.size]
                == ["skills", "whole", "cut", "capped", "by_name", "not_by_limit", "missing", "size"].map { list?[$0] as? Int })
            if let given { #expect(given.whole + given.cut + given.capped + given.byName == given.skills && given.writtenAt != nil) }

            let its = uses.filter { $0["agent"] as? String == agent }.compactMap { $0["skill"] as? String }
            #expect(browser.activity.byAgent[agent] == (agent == "cursor" ? nil : its.count.formatted()))
            #expect(Dictionary(uniqueKeysWithValues: (browser.activity.skillsByAgent[agent] ?? []).map { ($0.id, $0.found) }) == Dictionary(its.map { ($0, 1) }, uniquingKeysWith: +))
            if agent == "cursor" { #expect(browser.activity.heard.first { $0.id == agent }?.why != nil) }

            let named = home.needs(of: agent).flatMap { item -> [String] in if case .need(let those) = item { those.map { "\($0.kind) \($0.name ?? "")" } } else { [] } }
            let stops = problems.filter { ($0["agents"] as? [String] ?? []).contains(agent) && $0["kind"] as? String != "list" }.map { "\($0["kind"] as? String ?? "") \($0["name"] as? String ?? "")" }
            #expect(named.sorted() == stops.sorted())
        }

        browser.open(try #require(browser.shown.first).id)
        let ran = (try runs("look"), try runs("limit"), try runs("uses"))
        #expect(browser.page == nil && browser.wayBack?.id == "cursor")
        await browser.reread()
        #expect(try (runs("look"), runs("limit"), runs("uses")) == ran)
        browser.goBack()
        #expect(browser.page == .agent("cursor") && browser.wayBack == nil)
    }
    @Test func `a change made on the page of an agent is said there, and from elsewhere Undo and Redo lead back to that page`() async throws {
        try await addNeeds()
        let settings = home.appending(path: ".claude/settings.json")
        let before = try Data(contentsOf: settings)
        let browser = Browser(library: library)
        await browser.start()
        browser.shelf = .agent("claude")
        await browser.reread()
        let room = Home.Item.room("claude", try #require(browser.home.room(of: "claude")).next)
        let way = try #require(room.offers.first).way
        browser.home.take(way, of: room)
        // Home has the same command, and there it waits too.
        #expect(library.progress(at: .offer(way.args, nil)) != nil)
        try await settle()
        let after = try Data(contentsOf: settings)
        #expect(after != before && library.note?.place == .offer(way.args, "claude"))

        browser.shelf = .agent("pi")
        browser.undo()
        try await settle()
        #expect(try Data(contentsOf: settings) == before)
        #expect(browser.page == .agent("pi") && browser.library.unseen?.words != nil)
        browser.showUnseen()
        #expect(browser.page == .agent("claude") && library.note?.place == .offer(way.args, "claude"))

        // From the page of a skill too, also of one of this agent.
        browser.open(try #require(browser.shown.first).id)
        browser.redo()
        try await settle()
        #expect(try Data(contentsOf: settings) == after)
        #expect(browser.page == nil && browser.library.unseen?.words != nil)
        browser.showUnseen()
        #expect(browser.page == .agent("claude"))

        // Its page is gone once a terminal hides the agent. Then Home says it.
        browser.shelf = .agent("pi")
        _ = try await program.take(["agents", "hide", "claude"])
        await library.look()
        browser.undo()
        try await settle()
        #expect(try Data(contentsOf: settings) == before)
        browser.showUnseen()
        #expect(browser.page == .all && library.note != nil)
    }

    @Test func `what a number on Home or on the page of an agent leads to has that number`() async throws {
        try await addNeeds()
        let browser = Browser(library: library)
        await browser.start()
        let activity = browser.activity
        func lookElsewhere() throws {
            activity.lens = .init(agent: "claude", kind: .called)
            activity.day = try #require(activity.month.days.last).id
        }
        try lookElsewhere()
        browser.shelf = .agent("pi")
        browser.openActivity(of: "pi")
        #expect(browser.shelf == .activity && activity.tally.found.formatted() == activity.byAgent["pi"] && activity.tally.found > 0)
        try lookElsewhere()
        browser.shelf = .home
        browser.openActivity()
        #expect(activity.tally.found == activity.whole.found && activity.whole.found > 0)

        browser.filter = "no skill has these words"
        browser.shelf = .home
        browser.openPage(of: "pi")
        #expect(browser.shown.count == browser.count(on: .agent("pi")))
    }
}
