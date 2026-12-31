import SwiftUI

struct SkillPage: View {
    let skill: Skill
    let library: Library
    let history: History
    let navigation: Navigation
    /// Goes to another copy of this skill.
    let open: (Skill.ID) -> Void
    /// The skill that the history means by a name.
    let copy: (String) -> Skill.ID?
    let edit: () -> Void

    /// What `show` told, and its text as it is drawn.
    private struct Opened {
        var page: Page
        var text: NSAttributedString
    }

    /// Asks anew when the text is another one, and after every change and every look at the whole list. Apart from the page, which is not drawn
    /// again for a look that changed nothing.
    private struct Asking: ViewModifier {
        struct Question: Hashable {
            var skill: Skill.ID
            var mark: String?
            var look: Date?
            var changes: Int
            var tries: Int
        }

        let skill: Skill
        let library: Library
        let tries: Int
        let ask: () async -> Void

        func body(content: Content) -> some View {
            content.task(id: Question(skill: skill.id, mark: skill.mark, look: library.read, changes: library.changes, tries: tries)) { await ask() }
        }
    }

    private static let top = "top"

    @State private var position = ScrollPosition()
    @State private var opened: Opened?
    @State private var trouble: (skill: Skill.ID, words: String)?
    @State private var tries = 0
    /// What had happened when the page was asked for.
    @State private var known: Library.Moment?

    /// Whether what is there is about this skill. That of the skill before is never shown, or read out, under its name.
    private var isTold: Bool { opened?.page.id == skill.id }

    var body: some View {
        // The views stay from skill to skill and only their contents change. Made anew, a page took three times as long.
        ScrollViewReader { scroll in
            ScrollView {
                VStack(alignment: .leading, spacing: 24) {
                    header.id(Self.top)
                    SkillActs(skills: [skill], place: .page(skill.id), sources: isTold ? opened?.page.record.sources : nil, plugin: isTold ? opened?.page.plugin : nil, library: library, history: history)
                    if let faults = skill.header?.faults, !faults.isEmpty { FaultsCard(skill: skill, faults: faults, library: library) }
                    if isTold, let hiding = opened?.page.scripts.mayHide, !hiding.isEmpty { HidingCard(scripts: hiding) }
                    if library.repo != nil, isTold, let page = opened?.page {
                        repoSwitches(page)
                    }
                    switches
                    SkillFacts(
                        skill: skill, page: isTold ? opened?.page : nil, missing: trouble?.skill == skill.id ? "Not known" : " ", library: library, open: open)
                    SkillChanges(skill: skill, changes: isTold ? opened?.page.changes : nil, known: $known, library: library, copy: copy, open: open)
                    file
                }
                .frame(maxWidth: 720, alignment: .leading)
                .padding(.horizontal, 32)
                .padding(.top, 4)
                .padding(.bottom, 32)
                .frame(maxWidth: .infinity)
            }
            .background(Color("Page"))
            .scrollPosition($position)
            .onScrollGeometryChange(for: CGFloat.self) { $0.contentOffset.y + $0.contentInsets.top } action: { _, y in
                if isTold { navigation.pageY = y }
            }
            // Only restore once the text has its height. A later file change leaves the reader in place.
            .onChange(of: opened?.page.id) {
                if isTold, let y = navigation.returningTo {
                    navigation.returningTo = nil
                    position.scrollTo(y: y)
                }
            }
            // Selecting text can scroll without updating the binding, so always use the reader to reset.
            .onChange(of: skill.id) { scroll.scrollTo(Self.top, anchor: .bottom) }
        }
        .modifier(Asking(skill: skill, library: library, tries: tries, ask: ask))
    }

    private func ask() async {
        // The end of what this window changes now asks again.
        if library.isBusy, isTold { return }
        let now = library.moment
        do {
            let page = try await library.page(of: skill.id)
            if trouble == nil, opened?.page == page {
                known = now
                return
            }
            // The same text stays as it is drawn, and with it what the person has selected.
            var text = opened.flatMap { $0.page.id == page.id && $0.page.text == page.text ? $0.text : nil }
            if text == nil { text = Markdown.draw(await Markdown.parse(page.text)) }
            guard !Task.isCancelled, let text else { return }
            (opened, trouble, known) = (Opened(page: page, text: text), nil, now)
        } catch {
            if !Task.isCancelled { (opened, trouble) = (nil, (skill.id, error.words)) }
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(skill.name).font(.system(size: 24, weight: .semibold)).accessibilityAddTraits(.isHeader)
            if !skill.about.isEmpty { Text(skill.about).fixedSize(horizontal: false, vertical: true) }
            Text("\(skill.repo == nil ? "Global" : "Project") · \(skill.folder)").font(.callout).foregroundStyle(.secondary)
        }
        .textSelection(.enabled)
    }

    private var file: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text("SKILL.md").font(.callout.weight(.medium)).foregroundStyle(.secondary).accessibilityAddTraits(.isHeader)
                    Spacer()
                    Button("Open in Editor", action: edit).controlSize(.small)
                }
                Divider()
            }
            if let trouble, trouble.skill == skill.id {
                HStack {
                    Text(trouble.words).foregroundStyle(.secondary).textSelection(.enabled)
                    Button("Try Again") { tries += 1 }
                }
            } else if let opened {
                ReadingText(text: opened.text).opacity(isTold ? 1 : 0).accessibilityHidden(!isTold)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func repoSwitches(_ page: Page) -> some View {
        let options = ([page.all] + page.each).filter { $0.here?.isEmpty == false }
        return VStack(alignment: .leading, spacing: 8) {
            Text("Only in this repo").font(.headline)
            if options.isEmpty {
                Text("No agent offers a separate choice here.").foregroundStyle(.secondary)
            }
            ForEach(options, id: \.agent) { option in
                let name = option.agent.map(library.name) ?? "All agents"
                let place = Library.Place(skill: skill.id, agent: option.agent)
                let stand: any Stand = option.agent.flatMap { id in skill.each.first { $0.agent == id } as (any Stand)? } ?? skill.all
                HStack {
                    Text(name).accessibilityHidden(true)
                    Spacer()
                    WantSwitch(label: "\(name) in this repo", can: library.canChange ? option.here ?? [] : [],
                               why: nil, taken: library.shown(stand, of: skill.id).want) {
                        library.press($0, at: place, here: true)
                    }
                }
            }
        }
        .padding(16)
        .card()
    }

    private var switches: some View {
        VStack(alignment: .leading, spacing: 0) {
            if library.repo != nil {
                Text("Default choices").font(.headline).padding(.vertical, 8)
                Text("These can affect other folders. The switches show the current state in this repo.")
                    .font(.callout).foregroundStyle(.secondary)
            }
            SwitchRow(name: "All agents", logo: nil, stand: skill.all, skill: skill.id, place: Library.Place(skill: skill.id), library: library, history: history)
                .fontWeight(.semibold)
            Divider().padding(.vertical, 4)
            ForEach(skill.each, id: \.agent) { stand in
                SwitchRow(
                    name: library.name(of: stand.agent), logo: stand.agent, stand: stand, skill: skill.id,
                    place: Library.Place(skill: skill.id, agent: stand.agent), library: library, history: history)
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .background(Color("Card"), in: .rect(cornerRadius: 10))
        .overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(.separator) }
    }
}

/// One line of the switch card: who, the switch, and under it why it did not move.
struct SwitchRow: View {
    let name: String
    let logo: Agent.ID?
    let stand: any Stand
    let skill: Skill.ID
    let place: Library.Place
    let library: Library
    let history: History

    @State private var isSlow = false

    var body: some View {
        let progress = library.progress(at: place)
        let words = words(isSlow ? progress : nil)
        // With a state to show, the reason is about a choice that is missing: it waits until somebody asks. Without one it is
        // the answer itself.
        let hasState = shown.want != nil && !stand.can.isEmpty
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                if let logo { AgentLogo(agent: logo).foregroundStyle(.secondary).frame(width: 16).accessibilityHidden(true) }
                Text(name).fixedSize().accessibilityHidden(!stand.can.isEmpty)
                Spacer(minLength: 8)
                if isSlow { ProgressView().controlSize(.small).accessibilityLabel("Waiting for \(name)") }
                if let words { Text(words).font(.callout).foregroundStyle(.secondary).fontWeight(.regular) }
                if hasState, let why = stand.why {
                    MoreButton(name: "More about \(name)", words: why)
                }
                if !stand.can.isEmpty {
                    WantSwitch(
                        label: name, can: library.canChange ? stand.can : [],
                        why: library.why(stand), taken: shown.want
                    ) { library.press($0, at: place) }
                } else if let state = shown.want {
                    Text(state.title)
                }
            }
            .frame(minHeight: 24)
            if !hasState, shown != .unknown, let why = stand.why {
                Text(why).font(.callout).fontWeight(.regular).foregroundStyle(.secondary).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.leading, logo == nil ? 0 : 24)
            }
            SaidAtSwitch(place: place, library: library, history: history).padding(.leading, logo == nil ? 0 : 24)
        }
        .padding(.vertical, 5)
        // Most answers come within a few frames. A spinner that only flashes would be noise.
        .task(id: progress != nil) {
            if progress != nil { try? await Task.sleep(for: .milliseconds(150)) }
            if !Task.isCancelled { isSlow = progress != nil }
        }
    }

    private var shown: Library.Shown { library.shown(stand, of: skill) }

    /// What the switch cannot show by itself.
    private func words(_ progress: Library.Progress?) -> String? {
        if let progress { return progress == .working ? "Still working" : "Waiting" }
        return switch shown {
        case .told(.agentOnly) where !stand.can.isEmpty: "Only the agent may start it"
        case .told(.some): nil
        case .told(nil) where !(stand is Skill.One): nil
        default: library.words(stand, of: skill)
        }
    }
}

extension Library {
    /// Why a choice of a switch is closed.
    func why(_ stand: any Stand) -> String? { canChange ? stand.why : "Nothing can be changed until the folders of your agents are known and read." }

    /// How one agent stands to a skill.
    func words(_ stand: any Stand, of skill: Skill.ID) -> String {
        switch shown(stand, of: skill) {
        case .unknown: "Not known at the moment"
        case .told(let want?): want.title
        case .told(nil): (stand as? Skill.One).map(loads) == false ? "Not loaded" : "Not known"
        }
    }
}

/// What came of the last press at one switch, on the page of a skill and beside the grid.
struct SaidAtSwitch: View {
    let place: Library.Place
    let library: Library
    let history: History

    var body: some View {
        if let note = library.note, note.place == place {
            Text(note.words).font(.callout).fontWeight(.regular).foregroundStyle(.secondary)
                .onAppear { AccessibilityNotification.Announcement(note.words).post() }
        }
        if let complaint = library.complaints[place] { Complained(complaint: complaint, library: library, history: history).fontWeight(.regular) }
    }
}

/// What the program said about a press that did not do all it should.
struct Complained: View {
    let complaint: Library.Complaint
    let library: Library
    /// Says whether the change can still be taken back. Nothing in a row of the history, which has that button itself.
    let history: History?

    var body: some View {
        // When a part was done, the switches show it. What was not done is what the person has to hear.
        let left = complaint.left.map(line).joined(separator: "\n")
        let words = left.isEmpty ? complaint.said : left
        Label {
            Text(words)
        } icon: {
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(complaint.undo == nil ? .red : .orange)
        }
        .font(.callout)
        .textSelection(.enabled)
        .fixedSize(horizontal: false, vertical: true)
        .onAppear { AccessibilityNotification.Announcement(words).post() }
        HStack {
            if let undo = complaint.undo, let history, history.isResting || history.offersUndo(of: undo.id) {
                Button("Undo") { library.undo(undo) }.controlSize(.small).disabled(history.isResting)
            }
            if !left.isEmpty { MoreButton(name: "All that was done", words: complaint.said) }
        }
        .padding(.leading, 24)
    }

    private func line(_ left: Change.Left) -> String {
        let agent = left.agent.map(library.name) ?? "All agents"
        return left.why.contains(agent) ? left.why : "\(agent): \(left.why)"
    }
}

/// Words that wait until somebody asks for them.
private struct MoreButton: View {
    let name: String
    let words: String

    @State private var isOpen = false

    var body: some View {
        Button(name, systemImage: "info.circle") { isOpen = true }
            .labelStyle(.iconOnly)
            .buttonStyle(.borderless)
            .help(name)
            .popover(isPresented: $isOpen) {
                Text(words).font(.callout).fontWeight(.regular).textSelection(.enabled)
                    .frame(width: 340, alignment: .leading).fixedSize(horizontal: false, vertical: true).padding(14)
            }
    }
}
