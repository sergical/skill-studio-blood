import SwiftUI

/// What one agent sees: the list of skills it got last and what fills it, how often it used skills, and what stops it. Beside its skills, until one of them is chosen.
struct AgentPage: View {
    let agent: Agent
    let browser: Browser

    private static let first = 5
    /// The rows of which all is shown.
    @State private var whole: Set<Home.Item.ID> = []

    private var home: Home { browser.home }
    private var activity: Activity { browser.activity }

    var body: some View {
        let (room, needs) = (home.room(of: agent.id), home.needs(of: agent.id))
        let list = Home.Item.room(agent.id, room?.next ?? [])
        let said = Said(rows: [list] + needs, agent: agent.id, browser: browser)
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                title
                if home.trouble != nil || activity.trouble != nil || !said.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        if let trouble = home.trouble {
                            TroubleBar(words: "\(trouble.words)\(room == nil ? "" : " This is what was known before.")", browser: browser) { await browser.reread() }
                        }
                        if let words = activity.said { TroubleBar(words: words, browser: browser) { await browser.lookAgain() } }
                        said
                    }
                }
                section("The list it got last") {
                    if let room { told(room, list) } else if home.trouble == nil { quiet("Looking…") }
                }
                if let limit = room?.limit, let most = limit.longest.first {
                    section("What fills it most") {
                        quiet("In \(limit.unit == "tokens" ? "tokens" : "characters"), with the whole description").padding(.bottom, 4)
                        ForEach(limit.longest, id: \.self) { one in
                            let skill = one.id.flatMap(browser.library.skill)?.id
                            UseRow(name: one.name, help: skill == nil ? "It is not among the skills here" : "Open this skill", found: one.size, most: most.size, open: skill.map { id in { browser.open(id) } })
                        }
                    }
                }
                section("Used most in the last 30 days") { used }
                if let sessions = activity.sessionsByAgent[agent.id], !sessions.isEmpty {
                    section("Last sessions that used a skill") { ForEach(sessions) { SessionRow(session: $0) } }
                }
                section("What stops it") {
                    if !needs.isEmpty { rows(needs) } else if home.hasRead, home.trouble == nil {
                        if home.full.contains(agent.id) { quiet("No other problems") } else {
                            Label { Text("Nothing stops it") } icon: { Image(systemName: "checkmark.circle").foregroundStyle(.green) }
                        }
                    } else if home.trouble == nil { quiet("Looking…") }
                }
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
    }

    private var title: some View {
        let shelf = Browser.Shelf.agent(agent.id)
        func number(_ count: Int?) -> String { count.map { browser.words($0, on: shelf) } ?? "–" }
        return VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 10) {
                AgentLogo(agent: agent.id).foregroundStyle(.secondary).accessibilityHidden(true)
                Text(agent.name).font(.title).fontWeight(.semibold).accessibilityAddTraits(.isHeader)
            }
            Text("\(number(browser.count(on: shelf))) skills, \(number(browser.automatic(for: agent.id))) automatic").foregroundStyle(.secondary)
        }
    }

    private func section(_ words: String, @ViewBuilder _ content: () -> some View) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(words).font(.headline).accessibilityAddTraits(.isHeader).padding(.bottom, 6)
            content()
        }
    }

    private func quiet(_ words: String) -> some View {
        Text(words).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
    }

    // MARK: The list

    @ViewBuilder private func told(_ room: Home.Room, _ item: Home.Item) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            if let problem = home.fullness(of: agent.id) {
                Label { Text(problem.say).fontWeight(.semibold) } icon: { Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange) }
            }
            if let limit = room.limit, let list = limit.list {
                quiet("\(list.writtenAt.map { "On \($0.formatted(date: .long, time: .shortened))" } ?? "On a day that is not known"), in \(list.isHere ? "this folder" : "another folder")")
                Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 6) {
                    row("Skills", list.skills.formatted())
                    row("Whole", list.whole.formatted())
                    row("Shortened", list.cut.formatted())
                    if list.capped > 0 { row("Too long", "\(list.capped.formatted()), longer than it gives of any description") }
                    row("By name alone", byName(list))
                    row("Left out", list.missing.map { $0 == 0 ? "0" : "At least \($0.formatted())" } ?? "Not known")
                    row("Room", limit.room)
                    row("It took", size(list.size, limit))
                    row("All would take", "About \(size(limit.takes, limit))")
                }
                .font(.callout)
                .textSelection(.enabled)
                if let why = limit.why { quiet("A limit of your own would not count. \(why)") }
                if let costs = limit.costs, costs > 0 { quiet("With room for all of it, each new session begins with about \(costs.formatted()) tokens more.") }
            } else {
                // No limit is known, or no list: the program says which.
                Text(room.said.trimmingCharacters(in: .whitespacesAndNewlines)).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
            }
            if !item.ways.isEmpty {
                ViewThatFits(in: .horizontal) {
                    HStack { ways(item) }
                    VStack(alignment: .leading, spacing: 4) { ways(item) }
                }
                .controlSize(.small)
            }
            ForEach(item.places(on: agent.id), id: \.self) { place in
                if let complaint = browser.library.complaints[place] { Complained(complaint: complaint, library: browser.library, history: nil) }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .card()
    }

    @ViewBuilder private func ways(_ item: Home.Item) -> some View {
        ForEach(item.ways.filter { !$0.args.isEmpty }, id: \.self) { WayButton(way: $0, item: item, about: [], browser: browser) }
    }

    private func row(_ name: String, _ words: String) -> some View {
        GridRow {
            Text(name).foregroundStyle(.secondary).frame(minWidth: 84, alignment: .leading)
            Text(words).monospacedDigit().fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
        }
        .accessibilityElement(children: .combine)
    }

    private func byName(_ list: Limit.Given) -> String {
        let count = list.byName.formatted()
        if list.byName == 0 { return count }
        guard let other = list.notByLimit else { return "\(count). It is not known whether that was for want of room" }
        return other == 0 ? count : "\(count), \(other == list.byName ? "" : "\(other.formatted()) of them ")not for want of room"
    }

    private func size(_ size: Int, _ limit: Limit) -> String { "\(size.formatted()) \(limit.unit == "tokens" ? "tokens" : "characters")" }

    // MARK: Uses and problems

    @ViewBuilder private var used: some View {
        if !browser.library.historyAgents.contains(agent.id) {
            quiet("Reading history is off for this agent.")
        } else if let found = activity.byAgent[agent.id] {
            let skills = activity.skillsByAgent[agent.id] ?? []
            quiet("\(found) \(found == "1" ? "use" : "uses") in all").padding(.bottom, 4)
            ForEach(skills.prefix(Self.first)) { row in
                let copy = row.copy(in: browser.library.skills)
                UseRow(name: row.id, help: copy == nil ? "The copy that was used is not among the skills here" : "Open this skill", found: row.found, most: skills[0].found, open: copy.map { id in { browser.open(id) } })
            }
            Button("Show in Activity") { browser.openActivity(of: agent.id) }
                .controlSize(.small).padding(.top, 8)
        } else if activity.told != nil {
            quiet("Not known\(activity.heard.first { $0.id == agent.id }?.why.map { ": \($0)" } ?? "")")
        } else if activity.trouble == nil {
            quiet("Counting how often skills were used. The first time can take minutes.")
        } else {
            quiet("Not known")
        }
    }

    private func rows(_ items: [Home.Item]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(items) { item in
                if item != items.first { Divider() }
                // With several skills a row has their names alone, as on Home, until all of it is asked for.
                let isLong = if case .need(let problems) = item { problems.count > 1 } else { false }
                HomeRow(item: item, browser: browser, isWhole: !isLong || whole.contains(item.id))
                if isLong {
                    Button(whole.contains(item.id) ? "Show Less" : "Show Why") {
                        if whole.remove(item.id) == nil { whole.insert(item.id) }
                    }
                    .buttonStyle(.link).font(.callout)
                }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .card()
    }
}

/// One session of an agent: when it last used a skill, where it was, and which skills.
private struct SessionRow: View {
    let session: Uses.Session

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(session.skills.formatted(.list(type: .and))).lineLimit(1).frame(maxWidth: .infinity, alignment: .leading)
            Text(session.place.map { ($0 as NSString).lastPathComponent } ?? "Folder not known").lineLimit(1).foregroundStyle(.secondary)
            Text(session.at?.formatted(date: .abbreviated, time: .shortened) ?? "").monospacedDigit().foregroundStyle(.secondary).fixedSize()
        }
        .frame(height: 26)
        .help("\(session.skills.formatted(.list(type: .and))), in \(session.place ?? "a folder that is not known")")
        .accessibilityElement(children: .combine)
    }
}

extension View {
    /// The ground of what belongs together on a page.
    func card() -> some View {
        background(Color("Card"), in: .rect(cornerRadius: 10)).overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(.separator) }
    }
}
