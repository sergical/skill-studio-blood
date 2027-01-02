import AppKit
import SwiftUI

/// The same controls on first launch and in Settings, which also has what the app keeps for itself.
struct AgentChoices: View {
    let browser: Browser
    let settings: AppSettings
    @State private var managing = false
    /// Nothing changes until Save, as with the agents.
    @State private var draft: AppSettings.Choices

    init(browser: Browser, settings: AppSettings) {
        (self.browser, self.settings) = (browser, settings)
        _draft = State(initialValue: settings.choices)
    }

    private var setup: Setup { browser.setup }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                if let saved = setup.saved {
                    heading
                    choices(saved)
                    permission(saved)
                    if setup.editing { connections(saved) }
                    if setup.editing { AppChoices(draft: $draft, updates: settings.updates, crashes: settings.crashes) }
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
            Text(setup.editing ? "Settings" : "Welcome to Skill Studio")
                .font(.title).fontWeight(.semibold).accessibilityAddTraits(.isHeader)
            if !setup.editing { Text("Choose which agents to show. Hiding an agent leaves its skills in place.").foregroundStyle(.secondary) }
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
            Text(setup.editing ? "Hiding an agent leaves its skills in place. Keep at least one agent selected." : "Keep at least one agent selected.").font(.callout).foregroundStyle(.secondary)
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

    private func connections(_ settings: AgentSettings) -> some View {
        let agents = settings.agents.filter { $0.found && $0.shown }
        return VStack(alignment: .leading, spacing: 8) {
            Text("Skill Studio in your agents").font(.headline).accessibilityAddTraits(.isHeader)
            Text("A connected agent can look at your skills and change them when you ask it to. This happens at once, and the agent has it from its next session on.")
                .font(.callout).foregroundStyle(.secondary)
            VStack(spacing: 0) {
                ForEach(agents) { agent in
                    if agent.id != agents.first?.id { Divider() }
                    HStack(spacing: 8) {
                        AgentLogo(agent: agent.id).accessibilityHidden(true)
                        Text(agent.name)
                        Spacer()
                        if setup.connecting == agent.id {
                            ProgressView().controlSize(.small).accessibilityLabel("Connecting \(agent.name)")
                        } else if agent.server == "here" {
                            Text("Connected").font(.callout).foregroundStyle(.secondary)
                        } else {
                            if agent.server == "elsewhere" { Text("Uses another copy").font(.callout).foregroundStyle(.secondary) }
                            Button(agent.server == "elsewhere" ? "Use This One" : "Connect") { Task { await setup.connect(agent.id, browser.library) } }
                                .controlSize(.small)
                                .accessibilityLabel("Connect \(agent.name)")
                                .disabled(setup.connecting != nil)
                        }
                    }
                    .padding(.vertical, 10)
                }
            }
            .padding(.horizontal, 14)
            .card()
            if let connected = setup.connected {
                Text(connected.said).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                    .onChange(of: connected.said, initial: true) { AccessibilityNotification.Announcement(connected.said).post() }
            }
        }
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
                Button(setup.editing ? "Save" : "Continue") {
                    Task {
                        let isEditing = setup.editing
                        await setup.save(browser.library)
                        // A refused save leaves the sheet open, with nothing changed.
                        if isEditing, !setup.editing { settings.keep(draft) }
                    }
                }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
            }
        }
    }
}

/// What the app keeps for itself: colors, the editor, new versions and crash reports.
private struct AppChoices: View {
    @Binding var draft: AppSettings.Choices
    let updates: Updates
    let crashes: CrashReports
    /// The apps that say they open Markdown. The one that was chosen by hand may not say so.
    @State private var editors = NSWorkspace.shared.urlsForApplications(toOpen: AppSettings.markdown)

    /// What the list of editors can choose: an app, or to look for another one.
    private enum Editor: Hashable { case usual, app(URL), other }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("This app").font(.headline).accessibilityAddTraits(.isHeader)
            VStack(spacing: 0) {
                row("Colors") {
                    Picker("Colors", selection: $draft.look) { ForEach(AppSettings.Look.allCases, id: \.self) { Text($0.title).tag($0) } }
                }
                Divider()
                row("Open skills in") {
                    Picker("Open skills in", selection: editor) {
                        let usual = NSWorkspace.shared.urlForApplication(toOpen: AppSettings.markdown).map { " (\(name($0)))" } ?? ""
                        Text("Same as the Mac\(usual)").tag(Editor.usual)
                        Divider()
                        ForEach(apps, id: \.self) { Text(name($0)).tag(Editor.app($0)) }
                        Divider()
                        Text("Another App…").tag(Editor.other)
                    }
                }
                if updates.canLookByItself {
                    Divider()
                    row("Look for new versions") {
                        Toggle("Look for new versions", isOn: $draft.looksForVersions).toggleStyle(.switch).controlSize(.small)
                            .accessibilityLabel("Look for new versions")
                    }
                }
                if crashes.isOffered {
                    Divider()
                    row("Send crash reports") {
                        Toggle("Send crash reports", isOn: $draft.sendsCrashes).toggleStyle(.switch).controlSize(.small)
                            .accessibilityLabel("Send crash reports")
                    }
                }
            }
            .padding(.horizontal, 14)
            .card()
            if updates.canLookByItself {
                Text("A new version is installed only when you press Update and Restart.").font(.callout).foregroundStyle(.secondary)
            }
            if crashes.isOffered {
                Text("A crash report has the place in our code where it stopped, the versions of Skill Studio and macOS, and the kind of chip. Nothing about you or your skills.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func row(_ name: String, _ control: () -> some View) -> some View {
        HStack {
            Text(name).accessibilityHidden(true)
            Spacer()
            control().labelsHidden().fixedSize()
        }
        .padding(.vertical, 10)
    }

    private var apps: [URL] {
        let all = Set(editors + [draft.editor].compactMap(\.self))
        return all.sorted { name($0).localizedStandardCompare(name($1)) == .orderedAscending }
    }

    private func name(_ app: URL) -> String { FileManager.default.displayName(atPath: app.path).replacing(/\.app$/, with: "") }

    private var editor: Binding<Editor> {
        Binding {
            draft.editor.map(Editor.app) ?? .usual
        } set: { editor in
            switch editor {
            case .usual: draft.editor = nil
            case .app(let app): draft.editor = app
            case .other: lookForAnother()
            }
        }
    }

    private func lookForAnother() {
        let panel = NSOpenPanel()
        (panel.allowedContentTypes, panel.directoryURL, panel.prompt) = ([.application], URL(filePath: "/Applications"), "Choose")
        guard let window = NSApp.keyWindow else { return }
        panel.beginSheetModal(for: window) { if $0 == .OK, let app = panel.url { draft.editor = app } }
    }
}
