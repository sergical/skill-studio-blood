import SwiftUI

struct Sidebar: View {
    @Bindable var browser: Browser

    var body: some View {
        // A list lets the choice go to nothing; a shelf is always chosen here.
        List(selection: Binding { browser.shelf } set: { if let shelf = $0 { browser.shelf = shelf } }) {
            Label { Text("Home") } icon: { Image(systemName: "house").foregroundStyle(.secondary) }.tag(Browser.Shelf.home)
            row("Skills", .all) { Image(systemName: "square.stack.3d.up") }
            Label {
                HStack {
                    Text("Sources")
                    Spacer()
                    if let newer = browser.sources.newer?.newer, newer > 0 { Text("\(newer) newer").font(.callout).foregroundStyle(.tint) }
                }
            } icon: { Image(systemName: "shippingbox").foregroundStyle(.secondary) }
            .accessibilityElement(children: .combine)
            .tag(Browser.Shelf.sources)
            if browser.activity.isOffered || browser.shelf == .activity {
                Label { Text("Activity") } icon: { Image(systemName: "calendar").foregroundStyle(.secondary) }.tag(Browser.Shelf.activity)
            }
            if browser.history.isOffered || browser.shelf == .changes {
                let open = browser.history.unfinished.count
                Label {
                    HStack {
                        Text("Changes")
                        Spacer()
                        if open > 0 { Text("\(open) not finished").font(.callout).foregroundStyle(.orange) }
                    }
                } icon: { Image(systemName: "clock.arrow.circlepath").foregroundStyle(.secondary) }
                .accessibilityElement(children: .combine)
                .tag(Browser.Shelf.changes)
            }
            Section("How agents may use it") {
                // The last one only when there is such a skill: hardly anybody has one.
                ForEach(Want.choices + (browser.count(on: .want(.agentOnly)) ?? 0 > 0 ? [.agentOnly] : []), id: \.self) { want in
                    row(want.title, .want(want)) { Image(systemName: want.symbol) }
                }
            }
            Section("Agents") {
                ForEach(browser.library.agents) { agent in
                    row(agent.name, .agent(agent.id)) { AgentLogo(agent: agent.id) }
                }
            }
        }
        .listStyle(.sidebar)
    }

    private func row(_ title: String, _ shelf: Browser.Shelf, @ViewBuilder icon: () -> some View) -> some View {
        let count = browser.count(on: shelf)
        return Label {
            HStack {
                Text(title)
                Spacer()
                Text(count.map { browser.words($0, on: shelf) } ?? "–").font(.callout).monospacedDigit().foregroundStyle(.tertiary)
            }
        } icon: {
            icon().foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
        .tag(shelf)
    }
}

extension Want {
    var symbol: String {
        switch self {
        case .automatic: "sparkles"
        case .ask: "hand.raised"
        case .off: "moon"
        case .agentOnly: "cpu"
        }
    }
}

/// The agent's own mark, or a terminal for an agent this window has no picture of. The pictures are those of the present
/// app: from lobe-icons and pi, both under the MIT licence.
struct AgentLogo: View {
    let agent: Agent.ID

    var body: some View {
        if NSImage(named: agent) != nil {
            Image(agent, bundle: .main).resizable().scaledToFit().frame(width: 14, height: 14)
        } else {
            Image(systemName: "apple.terminal")
        }
    }
}
