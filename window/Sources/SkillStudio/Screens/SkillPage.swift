import SwiftUI

struct SkillPage: View {
    let skill: Skill
    let library: Library

    @State private var scroll = ScrollPosition(edge: .top)

    var body: some View {
        // The views stay from skill to skill and only their contents change. Made anew, a page took three times as long.
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                header
                switches
                SkillFile(skill: skill.id, mark: skill.mark, library: library)
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
        .background(Color("Page"))
        .scrollPosition($scroll)
        .onChange(of: skill.id) { scroll.scrollTo(edge: .top) }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(skill.name).font(.system(size: 24, weight: .semibold)).accessibilityAddTraits(.isHeader)
            Text(skill.about).fixedSize(horizontal: false, vertical: true)
            Text("\(skill.repo == nil ? "Global" : "Project") · \(skill.folder)").font(.callout).foregroundStyle(.secondary)
        }
        .textSelection(.enabled)
    }

    private var switches: some View {
        VStack(spacing: 0) {
            SwitchRow(name: "All agents", logo: nil, stand: skill.all, place: Library.Place(skill: skill.id), library: library)
                .fontWeight(.semibold)
            Divider().padding(.vertical, 4)
            ForEach(skill.each, id: \.agent) { stand in
                SwitchRow(
                    name: library.agents.first { $0.id == stand.agent }?.name ?? stand.agent, logo: stand.agent, stand: stand,
                    place: Library.Place(skill: skill.id, agent: stand.agent), library: library)
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .background(Color("Card"), in: .rect(cornerRadius: 10))
        .overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(.separator) }
    }
}

/// One line of the switch card: who, the switch, and under it why it did not move.
private struct SwitchRow: View {
    let name: String
    let logo: Agent.ID?
    let stand: any Stand
    let place: Library.Place
    let library: Library

    @State private var isSlow = false

    var body: some View {
        let progress = library.progress(at: place)
        let words = words(isSlow ? progress : nil)
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                if let logo { AgentLogo(agent: logo).foregroundStyle(.secondary).frame(width: 16).accessibilityHidden(true) }
                Text(name).fixedSize().accessibilityHidden(!stand.can.isEmpty)
                Spacer(minLength: 8)
                if isSlow { ProgressView().controlSize(.small).accessibilityLabel("Waiting for \(name)") }
                if let words { Text(words).font(.callout).foregroundStyle(.secondary).fontWeight(.regular) }
                if !stand.can.isEmpty {
                    WantSwitch(label: name, stand: stand, taken: shown.want) { library.press($0, at: place) }
                } else if let state = shown.want {
                    Text(state.title)
                }
            }
            .frame(minHeight: 24)
            if let complaint = library.complaints[place] {
                let words = ([complaint.said] + complaint.left.map(line)).joined(separator: "\n")
                Label(words, systemImage: "exclamationmark.triangle.fill")
                    .font(.callout)
                    .fontWeight(.regular)
                    .foregroundStyle(.red)
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                    .onAppear { AccessibilityNotification.Announcement(words).post() }
                // Only while it is this change that `undo` takes back.
                if let undo = complaint.undo, undo == library.newest?.id {
                    Button("Undo") { library.undo() }.controlSize(.small).disabled(library.isBusy).fontWeight(.regular)
                }
            }
        }
        .padding(.vertical, 5)
        // Most answers come within a few frames. A spinner that only flashes would be noise.
        .task(id: progress != nil) {
            if progress != nil { try? await Task.sleep(for: .milliseconds(150)) }
            if !Task.isCancelled { isSlow = progress != nil }
        }
    }

    private var shown: Library.Shown { library.shown(stand, of: place.skill) }

    /// What the switch cannot show by itself. Without a switch that is always the reason.
    private func words(_ progress: Library.Progress?) -> String? {
        if let progress { return progress == .working ? "Still working" : "Waiting" }
        return switch shown {
        case .unknown: "Not known at the moment"
        case .told(nil): stand.why
        case .told where stand.can.isEmpty: stand.why
        case .told(.agentOnly): "Only the agent may start it"
        case .told: nil
        }
    }

    private func line(_ left: Change.Left) -> String {
        let agent = left.agent.map { id in library.agents.first { $0.id == id }?.name ?? id } ?? "All agents"
        return "\(agent): \(left.why)"
    }
}

/// The body of SKILL.md.
private struct SkillFile: View {
    let skill: Skill.ID
    /// Another one means another text.
    let mark: String
    let library: Library

    private struct Question: Hashable {
        var skill: Skill.ID
        var mark: String
        var tries = 0
    }

    private enum Reply {
        case text(NSAttributedString)
        case trouble(Trouble)
    }

    @State private var reply: (skill: Skill.ID, Reply)?
    @State private var tries = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 8) {
                Text("SKILL.md").font(.callout.weight(.medium)).foregroundStyle(.secondary).accessibilityAddTraits(.isHeader)
                Divider()
            }
            Group {
                switch reply?.1 {
                case .text(let text): ReadingText(text: text)
                case .trouble(let trouble):
                    HStack {
                        Text(trouble.words).foregroundStyle(.secondary)
                        Button("Try Again") { tries += 1 }
                    }
                case nil: EmptyView()
                }
            }
            // The text of the skill before is never shown, or read out, under this one's name.
            .opacity(reply?.skill == skill ? 1 : 0)
            .accessibilityHidden(reply?.skill != skill)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .task(id: Question(skill: skill, mark: mark, tries: tries)) {
            do {
                let source = try await library.text(of: skill)
                let parsed = await Markdown.parse(source)
                guard !Task.isCancelled else { return }
                reply = (skill, .text(Markdown.draw(parsed)))
            } catch let error as Trouble {
                if !Task.isCancelled { reply = (skill, .trouble(error)) }
            } catch {}
        }
    }
}
