import SwiftUI

/// All skills by agents. The keyboard goes through the cells with the arrows, and the menu "Skill" changes the chosen one.
struct SkillGrid: View {
    @Bindable var browser: Browser
    @FocusState private var isFocused: Bool

    var body: some View {
        let shown = browser.shown
        let counts = Dictionary(shown.map { ($0.name, 1) }, uniquingKeysWith: +)
        ScrollViewReader { scroll in
            Table(shown, selection: $browser.chosen) {
                TableColumn("Skill") { NameCell(skill: $0, hasTwin: counts[$0.name] != 1, used: browser.order.words($0, by: browser.agent)) }.width(min: 110, ideal: 170)
                TableColumnForEach(browser.library.agents) { agent in
                    TableColumn(agent.name) { StateCell(skill: $0, agent: agent, hasTwin: counts[$0.name] != 1, browser: browser) }.width(min: 64, ideal: 70, max: 130)
                }
            }
            .scrollContentBackground(.hidden)
            .alternatingRowBackgrounds(shown.isEmpty ? .disabled : .enabled)
            .accessibilityLabel("Skills by agents")
            .focused($isFocused)
            .onKeyPress(.leftArrow) { step(-1) }
            .onKeyPress(.rightArrow) { step(1) }
            .onKeyPress(.return) {
                browser.wantsGrid = false
                return .handled
            }
            .onAppear {
                isFocused = true
                // The rows are new, so this needs no second layout.
                if let chosen = browser.chosen { scroll.scrollTo(chosen) }
            }
            .onChange(of: browser.rowCalls) { isFocused = true }
            .onChange(of: browser.chosen) { _, chosen in
                if !isFocused { show(chosen, scroll) }
            }
            // Not at each key of the search: with all rows back it takes a quarter of a second.
            .onChange(of: browser.filters) { old, new in
                if old.words == new.words { show(browser.chosen, scroll) }
            }
            .onChange(of: browser.order) { show(browser.shown.first?.id, scroll) }
        }
        .overlay { if shown.isEmpty { NoSkills(browser: browser) } }
        // Without it the rows go on above their header, behind the toolbar, which has no background.
        .padding(.top, 1)
    }

    /// Brings a row in sight, once the rows are those of now: before that it would go to where the row was. An optional is not the same ID to `scrollTo`.
    private func show(_ skill: Skill.ID?, _ scroll: ScrollViewProxy) {
        if let skill { Task { scroll.scrollTo(skill) } }
    }

    private func step(_ by: Int) -> KeyPress.Result {
        browser.stepColumn(by)
        if let target = browser.target, let agent = browser.column {
            AccessibilityNotification.Announcement("\(browser.library.name(of: agent)): \(browser.library.words(target.stand, of: browser.chosen ?? ""))").post()
        }
        return .handled
    }
}

private struct NameCell: View {
    let skill: Skill
    let hasTwin: Bool
    /// Its uses or its last use, when the rows are sorted by them.
    let used: String?

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Text(skill.name).lineLimit(1).layoutPriority(1)
            if hasTwin { Text(skill.folder).font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.head) }
            Spacer(minLength: 0)
            if let used { Text(used).font(.callout).monospacedDigit().foregroundStyle(.secondary).lineLimit(1).layoutPriority(2) }
        }
        .help(skill.about.isEmpty ? skill.folder : skill.about)
    }
}

/// How one agent stands to one skill, and the switch of that agent on the page of the skill, as a menu.
private struct StateCell: View {
    let skill: Skill
    let agent: Agent
    let hasTwin: Bool
    let browser: Browser

    var body: some View {
        let library = browser.library
        if let stand = skill.each.first(where: { $0.agent == agent.id }) {
            let place = Library.Place(skill: skill.id, agent: agent.id)
            let (words, taken) = (library.words(stand, of: skill.id), library.shown(stand, of: skill.id).want)
            let spoken = "\(skill.name)\(hasTwin ? ", \(skill.folder)" : ""), \(agent.name): \(words)"
            let isChosen = browser.chosen == skill.id && browser.column == agent.id
            Group {
                if stand.can.isEmpty {
                    label(words, taken).help(stand.why ?? words).accessibilityElement(children: .ignore).accessibilityLabel(spoken)
                } else {
                    Menu {
                        ForEach(Want.choices, id: \.self) { want in
                            Toggle(want.title, isOn: Binding { taken == want } set: { _ in
                                choose()
                                library.press(want, at: place)
                            })
                            .disabled(!library.canChange || !stand.can.contains(want))
                        }
                        // The reason can be long, and stands beside the grid.
                        if library.why(stand) != nil {
                            Divider()
                            Button("Why Not the Others") { choose() }
                        }
                    } label: {
                        label(words, taken)
                    }
                    .menuStyle(.button)
                    .buttonStyle(.plain)
                    .menuIndicator(.hidden)
                    .accessibilityLabel(spoken)
                }
            }
            .opacity(library.progress(at: place) == nil ? 1 : 0.4)
            .padding(.horizontal, 6)
            .padding(.vertical, 2)
            .background { if isChosen { RoundedRectangle(cornerRadius: 5).strokeBorder(.primary.opacity(0.7), lineWidth: 1.5) } }
            .contentShape(.rect)
            .simultaneousGesture(TapGesture().onEnded { choose() })
            .accessibilityAddTraits(isChosen ? .isSelected : [])
        }
    }

    private func label(_ words: String, _ taken: Want?) -> some View {
        let short = switch taken {
        case .automatic: "Auto"
        case .ask: "Ask"
        case .off: "Off"
        case .agentOnly: "Agent"
        case nil: words == "Not loaded" ? "–" : "Not known"
        }
        return HStack(spacing: 5) {
            if let taken { Image(systemName: taken.symbol).imageScale(.small).frame(width: 14) }
            Text(short).lineLimit(1)
        }
        // Automatic is how almost every skill stands, so the others stand out.
        .foregroundStyle(taken == nil || taken == .automatic ? .secondary : .primary)
        .fontWeight(taken == nil || taken == .automatic ? .regular : .medium)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func choose() { (browser.chosen, browser.column) = (skill.id, agent.id) }
}

/// Beside the grid: every filter, and what there is to say about the chosen cell.
struct GridSide: View {
    let browser: Browser

    var body: some View {
        let library = browser.library
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Form {
                    FilterPickers(browser: browser)
                    SortPicker(browser: browser)
                }
                if let skill = browser.chosen.flatMap(library.skill), let target = browser.target, case .one(_, let agent?) = target.place {
                    VStack(alignment: .leading, spacing: 6) {
                        Divider().padding(.bottom, 8)
                        Text(skill.name).font(.headline).accessibilityAddTraits(.isHeader)
                        Text("\(library.name(of: agent)): \(library.words(target.stand, of: skill.id))")
                        if let why = library.why(target.stand) { Text(why).foregroundStyle(.secondary) }
                        ForEach([target.place, Library.Place(skill: skill.id)], id: \.self) { place in
                            SaidAtSwitch(place: place, library: library, history: browser.history)
                            if library.newest == place, let words = library.newestWords {
                                HStack(alignment: .firstTextBaseline) {
                                    Text("Changed to: \(words)").foregroundStyle(.secondary)
                                    Button("Undo") { browser.undo() }.controlSize(.small).disabled(library.isBusy)
                                }
                            }
                        }
                        Button("Open Its Page") { browser.wantsGrid = false }.controlSize(.small).padding(.top, 4)
                    }
                    .font(.callout)
                    .fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}
