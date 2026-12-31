import Foundation
import Observation

/// Blood tells the window which agents are here and which have a separate history exclusion.
nonisolated struct AgentSettings: Decodable, Sendable {
    struct Row: Decodable, Identifiable, Sendable {
        var id: Agent.ID
        var name: String
        var found, shown, excluded: Bool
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

    func edit() {
        (saved, problem, editing) = (nil, nil, true)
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
