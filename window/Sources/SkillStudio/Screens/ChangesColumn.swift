import SwiftUI

/// What was changed, by day, with what did not finish above it. The page beside it is that of a skill of the chosen change.
struct ChangesColumn: View {
    @Bindable var browser: Browser
    @FocusState private var isFocused: Bool

    var body: some View {
        let history = browser.history
        let open = history.unfinished
        let days = Dictionary(grouping: history.changes.filter { $0.state != .unfinished }, by: \.day).sorted { $0.key > $1.key }
        VStack(spacing: 0) {
            BelowTitle()
            if let trouble = history.trouble {
                TroubleBar(words: "\(trouble.words)\(history.hasRead ? " This is what was known before." : "")", browser: browser) { await browser.reread() }
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
            }
            List(selection: $browser.change) {
                if !open.isEmpty { Section("Not finished") { rows(open) } }
                ForEach(days, id: \.key) { day, changes in
                    Section(Past.title(of: day)) { rows(changes) }
                }
            }
            .listStyle(.inset)
            .focused($isFocused)
            .onAppear { isFocused = true }
            .scrollContentBackground(.hidden)
            .overlay {
                if history.hasRead, history.changes.isEmpty {
                    ContentUnavailableView("Nothing was changed yet", systemImage: "clock.arrow.circlepath", description: Text("What you switch, add or remove will be here, with a way back."))
                }
            }
        }
        .background(Color("Page"))
        .navigationTitle("Changes")
        .navigationSubtitle(history.changes.isEmpty ? "" : "\(history.hasMore ? "The newest " : "")\(history.changes.count.formatted()) \(history.changes.count == 1 ? "change" : "changes")")
    }

    private func rows(_ changes: [Past]) -> some View {
        ForEach(changes) { change in
            ChangeRow(change: change, library: browser.library, isWhole: browser.change == change.id, isResting: browser.history.isResting, copy: browser.copy) {
                browser.change = change.id
                browser.open($0)
            }
            .padding(.vertical, 4)
            // One that did not finish stands above, however old it is.
            .onAppear { if change.id == browser.history.changes.last(where: { $0.state != .unfinished })?.id { Task { await browser.history.readMore() } } }
        }
    }
}

/// Stands above what scrolls in a column. The first thing there would slide under the title, which has no ground of its own.
struct BelowTitle: View {
    var body: some View { Color.clear.frame(height: 1).accessibilityHidden(true) }
}

/// One change: what, to which skills, for whom and when, how it stands, and what the program offers to do about it or why there is nothing.
struct ChangeRow: View {
    let change: Past
    let library: Library
    /// Whether all of a long reason and of many names is shown.
    let isWhole: Bool
    /// Whether something happened since the row was read. Its buttons are then those from before.
    let isResting: Bool
    /// The page of a skill of this name, if there is one.
    let copy: (String) -> Skill.ID?
    let open: (Skill.ID) -> Void

    private static let few = 3

    var body: some View {
        let words = change.words(library.name)
        let progress = library.progress(at: .change(change.id))
        // Two changes of one skill differ by agent and time.
        let spoken = "\(words.whole), \(Past.title(of: change.day)), \(meta(words))"
        let isBack = change.state == .takenBack || change.state == .letGo
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline) {
                Text(words.title).fontWeight(.semibold).foregroundStyle(isBack ? .secondary : .primary)
                Spacer(minLength: 8)
                Text(progress.map { $0 == .working ? "Still working" : "Waiting" } ?? change.state.title)
                    .font(.callout).foregroundStyle(change.state == .unfinished ? AnyShapeStyle(.orange) : AnyShapeStyle(.secondary)).fixedSize()
            }
            if !words.skills.isEmpty { names(words.skills) }
            Text(meta(words)).font(.callout).foregroundStyle(.secondary)
            if let why = change.why {
                Text(why).font(.callout).foregroundStyle(.secondary).lineLimit(isWhole ? nil : 2).help(isWhole ? "" : why)
            }
            if !change.next.isEmpty {
                HStack {
                    ForEach(change.next, id: \.self) { way in
                        Button(way.say) { library.take(way, of: change) }
                            .accessibilityLabel("\(way.say): \(spoken)")
                    }
                }
                .controlSize(.small)
                .disabled(!library.canChange || isResting || progress != nil)
            }
            if let complaint = library.complaints[.change(change.id)] { Complained(complaint: complaint, library: library, history: nil) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("\(spoken), \(change.state.title)")
    }

    private func names(_ skills: [String]) -> some View {
        let shown = isWhole ? skills : Array(skills.prefix(Self.few))
        return VStack(alignment: .leading, spacing: 2) {
            ForEach(shown, id: \.self) { name in
                if let skill = copy(name) {
                    Button(name) { open(skill) }.buttonStyle(.link).help("Open this skill")
                } else {
                    Text(name).help("No skill has this name now")
                }
            }
            if shown.count < skills.count { Text("and \(skills.count - shown.count) more").foregroundStyle(.secondary) }
        }
        .lineLimit(1)
    }

    private func meta(_ words: Past.Words) -> String {
        let all = Set(library.agents.map(\.id))
        let who = change.agents.isEmpty ? nil : all.isSubset(of: change.agents) ? "All agents" : change.agents.map(library.name).formatted(.list(type: .and))
        return [change.time, who, words.place].compactMap(\.self).joined(separator: " · ")
    }
}

extension Past {
    /// The time as the clock showed it then.
    var time: String? {
        guard let at, at.count > 15, let hour = Int(at.dropFirst(11).prefix(2)), let minute = Int(at.dropFirst(14).prefix(2)) else { return nil }
        return Date(timeIntervalSince1970: Double(hour * 3600 + minute * 60)).formatted(Date.FormatStyle(timeZone: .gmt).hour().minute())
    }

    static func title(of day: String) -> String {
        guard let date = Month.date(day), let today = Month.date(Date.now.formatted(Date.ISO8601FormatStyle(timeZone: .current).year().month().day())) else { return "Day not known" }
        switch today.timeIntervalSince(date) / 86400 {
        case 0: return "Today"
        case 1: return "Yesterday"
        case 2..<300: return date.formatted(Date.FormatStyle(timeZone: .gmt).weekday(.wide).month(.wide).day())
        default: return date.formatted(Date.FormatStyle(timeZone: .gmt).year().month(.wide).day())
        }
    }
}

/// The last changes of a skill, as its page told them.
struct SkillChanges: View {
    let skill: Skill
    /// Nothing when they are not known.
    let changes: [Past]?
    /// What had happened when the page was asked for. Bound, so that the page is not drawn again for each look.
    @Binding var known: Library.Moment?
    let library: Library
    let copy: (String) -> Skill.ID?
    let open: (Skill.ID) -> Void

    @State private var isOpen = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            // Not a `DisclosureGroup`: there only the small triangle takes a click.
            Button { isOpen.toggle() } label: {
                HStack(spacing: 6) {
                    Image(systemName: "chevron.right").font(.caption.weight(.semibold)).rotationEffect(.degrees(isOpen ? 90 : 0)).foregroundStyle(.secondary)
                    Text("Last changes")
                }
                .contentShape(.rect)
            }
            .buttonStyle(.plain)
            .accessibilityValue(isOpen ? "Open" : "Closed")
            if isOpen {
                VStack(alignment: .leading, spacing: 0) {
                    if let changes {
                        if changes.isEmpty { Text("Skill Studio did not change \(skill.name) yet.") }
                        ForEach(changes) { change in
                            ChangeRow(
                                change: change, library: library, isWhole: true, isResting: known != library.moment, copy: { $0 == skill.name ? nil : copy($0) }, open: open
                            )
                            .padding(.vertical, 8)
                            if change.id != changes.last?.id { Divider() }
                        }
                    } else {
                        Text("Not known")
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.leading, 14)
                .padding(.top, 4)
            }
        }
        .font(.callout)
    }
}
