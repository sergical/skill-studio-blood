import SwiftUI

struct SkillPage: View {
    let skill: Skill
    let library: Library

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                header
                switches
                SkillFile(skill: skill.id, library: library)
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
        .background(Color("Page"))
        // A new skill starts at its top.
        .id(skill.id)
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
            ForEach(skill.agents, id: \.agent) { stand in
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
    let stand: Stand
    let place: Library.Place
    let library: Library

    @State private var isSlow = false

    var body: some View {
        let isWaiting = library.isWaiting(at: place)
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                if let logo { AgentLogo(agent: logo).foregroundStyle(.secondary).frame(width: 16).accessibilityHidden(true) }
                Text(name).accessibilityHidden(!stand.can.isEmpty)
                Spacer(minLength: 8)
                if isSlow { ProgressView().controlSize(.small).accessibilityLabel("Waiting for \(name)") }
                if stand.can.isEmpty {
                    Text(stand.why).font(.callout).foregroundStyle(.secondary).fontWeight(.regular)
                } else {
                    WantSwitch(label: name, stand: stand) { library.press($0, at: place) }
                }
            }
            .frame(minHeight: 24)
            if let refusal = library.refusals[place] {
                Label(refusal, systemImage: "exclamationmark.triangle.fill")
                    .font(.callout)
                    .fontWeight(.regular)
                    .foregroundStyle(.red)
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                    .onAppear { AccessibilityNotification.Announcement(refusal).post() }
            }
        }
        .padding(.vertical, 5)
        // Most answers come within a few frames. A spinner that only flashes would be noise.
        .task(id: isWaiting) {
            if isWaiting { try? await Task.sleep(for: .milliseconds(150)) }
            if !Task.isCancelled { isSlow = isWaiting }
        }
    }
}

/// The body of SKILL.md.
private struct SkillFile: View {
    let skill: Skill.ID
    let library: Library

    @State private var text: NSAttributedString?
    @State private var trouble: Trouble?
    @State private var tries = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 8) {
                Text("SKILL.md").font(.callout.weight(.medium)).foregroundStyle(.secondary).accessibilityAddTraits(.isHeader)
                Divider()
            }
            if let text {
                ReadingText(text: text)
            } else if let trouble {
                HStack {
                    Text(trouble.words).foregroundStyle(.secondary)
                    Button("Try Again") { tries += 1 }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .task(id: tries) {
            do {
                let source = try await library.text(of: skill)
                let parsed = await Markdown.parse(source)
                guard !Task.isCancelled else { return }
                (text, trouble) = (Markdown.draw(parsed), nil)
            } catch let error as Trouble {
                trouble = error
            } catch {}
        }
    }
}
