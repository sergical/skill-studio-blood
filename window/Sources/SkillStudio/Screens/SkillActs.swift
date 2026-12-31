import SwiftUI

/// What can be done with the files of a skill, and what came of it.
struct SkillActs: View {
    let skill: Skill
    /// Where it comes from. Empty for one made by hand, and nothing until that is known.
    let sources: [String]?
    let library: Library
    let history: History

    var body: some View {
        let place = Library.Place.page(skill.id)
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                if sources?.isEmpty == false {
                    Button("Update…") { library.plan(.update, for: skill) }
                    Button("Keep as My Own…") { library.plan(.own, for: skill) }
                    Button("Back to the Original…") { library.plan(.original, for: skill) }
                }
                Button("Remove…") { library.plan(.remove, for: skill) }
                if let progress = library.progress(at: place) {
                    ProgressView().controlSize(.small)
                    Text(progress == .working ? "Still working" : "Waiting").font(.callout).foregroundStyle(.secondary)
                }
            }
            .disabled(!library.canChange || library.progress(at: place) != nil)
            SaidAtSwitch(place: place, library: library, history: history)
        }
    }
}

/// What a command about a skill would do, in the program's own words, before it runs.
struct ReviewAct: View {
    let plan: Library.Plan
    let browser: Browser

    /// The command that is shown now: the one that was pressed, or a way out that the program offered.
    @State private var shown: Library.Plan?
    @State private var told: Weighed?
    /// How often it was asked for: the same command can be read again.
    @State private var round = 0
    @State private var problem: String?

    var body: some View {
        let plan = shown ?? plan
        VStack(alignment: .leading, spacing: 14) {
            Text(title).font(.title2).bold()
            ScrollView {
                if let text = told?.said ?? problem {
                    Text(text).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                } else { ProgressView("Checking…").frame(maxWidth: .infinity) }
            }
            if let told {
                ForEach(plan.toDo(after: told), id: \.self) { Text($0).textSelection(.enabled) }
                ForEach(plan.ways(after: told), id: \.self) { way in
                    Button(way.say) {
                        var other = plan
                        other.args = way.args
                        (shown, self.told, problem, round) = (other, nil, nil, round + 1)
                    }
                }
            }
            HStack {
                Spacer()
                let command = told?.confirm
                Button(command == nil && told != nil ? "Close" : "Cancel") { browser.library.plan = nil }.keyboardShortcut(.cancelAction)
                if told == nil || command != nil {
                    Button(verb(command ?? plan.args)) {
                        if let command { browser.confirm(self.plan, command, allowing: told?.isShared == true) }
                    }
                    .disabled(command == nil)
                    .buttonStyle(.borderedProminent)
                }
            }
        }
        .padding(24)
        .frame(width: 560, height: 440)
        .task(id: round) {
            do throws(Trouble) { told = try await browser.library.weigh(plan) } catch { problem = error.words }
        }
    }

    private var title: String {
        switch plan.act {
        case .mend: "Mend \(plan.name)?"
        case .update: "Update \(plan.name)?"
        case .original: "Take \(plan.name) as its source has it?"
        case .own: "Keep \(plan.name) as your own?"
        case .remove: "Remove \(plan.name)?"
        }
    }

    /// The button says what its command does, and that it takes trust.
    private func verb(_ args: [String]) -> String {
        let does = switch args.first {
        case "fix": "Mend"
        case "own": "Keep as My Own"
        case "remove": "Remove"
        default: args.contains("--original") ? "Take the Original" : "Update"
        }
        return args.contains("--trust") ? "Trust and \(does)" : does
    }
}
