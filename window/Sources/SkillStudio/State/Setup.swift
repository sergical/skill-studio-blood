import Foundation
import Observation

/// Blood tells the window which agents are here and which have a separate history exclusion.
nonisolated struct AgentSettings: Decodable, Sendable {
    struct Row: Decodable, Identifiable, Sendable {
        var id: Agent.ID
        var name: String
        var found, shown, excluded: Bool
        /// What it starts for our MCP server: this app, `elsewhere` another copy, or `none`. `unknown` when its settings cannot be read.
        var server: String
    }

    var agents: [Row]
    var history: Bool?
}

/// One draft, shared by the welcome screen and Settings. Nothing changes until Continue or Save.
@Observable
final class Setup {
    private(set) var isOpen = false
    var editing = false
    private(set) var busy = false
    private(set) var saved: AgentSettings?
    private(set) var problem: String?
    private(set) var notice: String?
    var shown: Set<Agent.ID> = []
    var history = false
    /// The agent that is being connected, and what came of the last one.
    private(set) var connecting: Agent.ID?
    private(set) var connected: (agent: Agent.ID, said: String)?

    func edit() {
        (saved, problem, connected, editing) = (nil, nil, nil, true)
    }

    func load(_ library: Library) async {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        do throws(Trouble) {
            let settings = try await library.settings()
            saved = settings
            problem = nil
            shown = Set(settings.agents.filter(\.shown).map(\.id))
            history = settings.history ?? false
            if !editing, settings.history != nil { isOpen = true }
        } catch {
            problem = error.words
        }
    }

    /// Adds our MCP server to an agent, at once: its own program does it, and Cancel cannot take it back.
    func connect(_ agent: Agent.ID, _ library: Library) async {
        guard !busy, connecting == nil else { return }
        connecting = agent
        defer { connecting = nil }
        do throws(Trouble) { connected = (agent, try await library.connect(agent)) } catch { connected = (agent, error.words) }
        // The choices that are not saved yet stay as they are on screen.
        if let now = try? await library.settings() { saved?.agents = now.agents }
    }

    func save(_ library: Library) async {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        if let saved {
            let permission = history == saved.history ? "keep" : history ? "on" : "off"
            var args = ["agents", "settings", permission]
            for agent in saved.agents where shown.contains(agent.id) != agent.shown {
                args.append((agent.shown ? "hide=" : "show=") + agent.id)
            }
            do throws(Trouble) {
                try await library.saveSettings(args)
                (problem, notice) = (nil, nil)
            } catch {
                problem = error.words
                if editing { return }
            }
        }
        if let problem {
            library.skipHistory()
            let what = saved == nil ? "Couldn’t load your choices." : "Couldn’t save your choices."
            notice = "\(what) History is off for this session. \(problem)"
        }
        if editing {
            await library.look()
            editing = false
        } else {
            isOpen = true
        }
    }
}
