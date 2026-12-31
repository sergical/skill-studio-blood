import SwiftUI

/// The skills that were used most, and how each agent stands. Beside what needs the person.
struct HomePage: View {
    let browser: Browser

    private static let first = 5

    var body: some View {
        if browser.isEmpty {
            ContentUnavailableView("There are no skills on this Mac yet", systemImage: "square.stack.3d.up")
        } else if browser.library.hasList {
            content
        } else {
            Color.clear
        }
    }

    private var content: some View {
        let activity = browser.activity
        let used = activity.whole.skills
        return ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                if let said = activity.said { TroubleBar(words: said, browser: browser) { await browser.lookAgain() } }
                if !used.isEmpty {
                    VStack(alignment: .leading, spacing: 0) {
                        heading("Most used in the last 30 days")
                        ForEach(used.prefix(Self.first)) { row in
                            let copy = row.copy(in: browser.library.skills)
                            UseRow(name: row.id, help: copy == nil ? "The copy that was used is not among the skills here" : "Open this skill", found: row.found, most: used[0].found, open: copy.map { id in { browser.open(id) } })
                        }
                        Button("Show All Activity") { browser.openActivity() }.controlSize(.small).padding(.top, 8)
                    }
                }
                if !browser.library.agents.isEmpty {
                    VStack(alignment: .leading, spacing: 0) {
                        heading("Agents")
                        agents
                        if activity.isCounting { Text("Counting what is new…").font(.callout).foregroundStyle(.secondary).padding(.top, 8) }
                    }
                }
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
    }

    private func heading(_ words: String) -> some View {
        Text(words).font(.headline).accessibilityAddTraits(.isHeader).padding(.bottom, 6)
    }

    private var agents: some View {
        Grid(alignment: .trailing, horizontalSpacing: 20, verticalSpacing: 0) {
            GridRow {
                Text("Agent").gridColumnAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                Text("Skills")
                Text("Automatic")
                Text("Uses in 30 days")
            }
            .font(.callout).foregroundStyle(.secondary).padding(.vertical, 6)
            .accessibilityHidden(true)
            ForEach(browser.library.agents) { agent in
                Divider().gridCellUnsizedAxes(.horizontal)
                row(agent)
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 4)
        .card()
    }

    private func row(_ agent: Agent) -> some View {
        let shelf = Browser.Shelf.agent(agent.id)
        let skills = browser.count(on: shelf).map { browser.words($0, on: shelf) } ?? "–"
        let automatic = browser.automatic(for: agent.id).map { browser.words($0, on: shelf) } ?? "–"
        let uses = browser.activity.byAgent[agent.id]
        let allowed = browser.library.historyAgents.contains(agent.id)
        let isFull = browser.home.full.contains(agent.id)
        return GridRow(alignment: .firstTextBaseline) {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 8) {
                    AgentLogo(agent: agent.id).foregroundStyle(.secondary).frame(width: 16).accessibilityHidden(true)
                    Button(agent.name) { browser.openPage(of: agent.id) }.buttonStyle(.link)
                        .help("Show its skills")
                        .accessibilityLabel("\(agent.name), \(skills) skills, \(automatic) automatic, \(uses.map { "\($0) uses in 30 days" } ?? (allowed ? "uses not known" : "history off"))\(isFull ? ", its list is over its limit" : "")")
                }
                if isFull { Text("Its list is over its limit").font(.callout).foregroundStyle(.orange).padding(.leading, 24).accessibilityHidden(true) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            Text(skills).monospacedDigit().accessibilityHidden(true)
            Text(automatic).monospacedDigit().accessibilityHidden(true)
            Text(allowed ? uses ?? (browser.activity.told == nil ? "–" : "Not known") : "History off").monospacedDigit().foregroundStyle(uses == nil ? .secondary : .primary).accessibilityHidden(true)
        }
        .padding(.vertical, 8)
    }
}
