import SwiftUI

/// The same controls on first launch and in Settings.
struct AgentChoices: View {
    let browser: Browser
    @State private var managing = false
    private var setup: Setup { browser.setup }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                if let settings = setup.saved {
                    heading
                    choices(settings)
                    permission(settings)
                } else if setup.problem == nil {
                    ProgressView("Looking for agents…").frame(maxWidth: .infinity)
                }
                if let problem = setup.problem {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(setup.saved == nil ? "Couldn’t load agent settings" : "Couldn’t save your choices").font(.headline)
                        Text(problem).textSelection(.enabled)
                        if setup.saved == nil {
                            if !setup.editing { Text("You can continue without history and try again in Settings.") }
                            Button("Try Again") { Task { await setup.load(browser.library) } }
                        }
                    }
                    .onChange(of: problem, initial: true) { AccessibilityNotification.Announcement(problem).post() }
                }
                if setup.saved != nil || setup.problem != nil { actions }
            }
            .disabled(setup.busy)
            .frame(maxWidth: 440, alignment: .leading)
            .padding(32)
            .frame(maxWidth: .infinity)
        }
        .defaultScrollAnchor(.center, for: .alignment)
        .background(Color("Page"))
        .task { await setup.load(browser.library) }
        .sheet(isPresented: $managing) { RepoSettings(browser: browser) }
    }

    private var heading: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(setup.editing ? "Agents and history" : "Welcome to Skill Studio")
                .font(.title).fontWeight(.semibold).accessibilityAddTraits(.isHeader)
            Text("Choose which agents to show. Hiding an agent leaves its skills in place.").foregroundStyle(.secondary)
        }
    }

    private func choices(_ settings: AgentSettings) -> some View {
        let found = settings.agents.filter(\.found)
        let rows = found.isEmpty ? settings.agents : found
        let selected = rows.filter { setup.shown.contains($0.id) }
        return VStack(alignment: .leading, spacing: 8) {
            Text(found.isEmpty ? "No agents found yet" : "Found on this Mac").font(.headline).accessibilityAddTraits(.isHeader)
            if found.isEmpty {
                Text("Until an agent is found, Skill Studio shows all the agents you select.").foregroundStyle(.secondary)
            }
            VStack(spacing: 0) {
                ForEach(rows) { agent in
                    if agent.id != rows.first?.id { Divider() }
                    Toggle(isOn: Binding {
                        setup.shown.contains(agent.id)
                    } set: { show in
                        if show { setup.shown.insert(agent.id) } else { setup.shown.remove(agent.id) }
                    }) {
                        HStack(spacing: 8) {
                            AgentLogo(agent: agent.id).accessibilityHidden(true)
                            Text(agent.name)
                            Spacer()
                            if agent.excluded { Text("History excluded").font(.callout).foregroundStyle(.secondary) }
                        }
                    }
                    .toggleStyle(.checkbox)
                    .disabled(selected.count == 1 && selected.first?.id == agent.id)
                    .padding(.vertical, 10)
                }
            }
            .padding(.horizontal, 14)
            .card()
            Text("Keep at least one agent selected.").font(.callout).foregroundStyle(.secondary)
        }
    }

    private func permission(_ settings: AgentSettings) -> some View {
        @Bindable var setup = setup
        return Toggle(isOn: $setup.history) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Read agent history").font(.headline)
                Text("Use local session logs to find projects and count skill uses. Your history stays on this Mac.")
                    .font(.callout).foregroundStyle(.secondary)
                if settings.agents.contains(where: \.excluded) {
                    Text("Your individual history exclusions still apply.").font(.callout).foregroundStyle(.secondary)
                }
            }
        }
        .toggleStyle(.switch)
        .accessibilityLabel("Read agent history")
        .accessibilityHint("Find projects and count skill uses on this Mac. Individual history exclusions still apply.")
    }

    private var actions: some View {
        HStack {
            if setup.editing { Button("Manage Repos…") { managing = true } }
            if !setup.editing { Text("You can change this in Settings.").font(.callout).foregroundStyle(.secondary) }
            Spacer()
            if setup.editing {
                Button("Cancel") { setup.editing = false }.keyboardShortcut(.cancelAction)
            }
            if !setup.editing || setup.saved != nil {
                Button(setup.editing ? "Save" : "Continue") { Task { await setup.save(browser.library) } }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
            }
        }
    }
}
