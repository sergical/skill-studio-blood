import SwiftUI

/// What needs the person, the worst first, and what is worth changing. Each row has what the program offers for it.
struct HomeColumn: View {
    @Bindable var browser: Browser
    @FocusState private var isFocused: Bool

    private static let first = 5

    private var home: Home { browser.home }

    var body: some View {
        @Bindable var home = browser.home
        let (needs, advice, history) = (home.needs, home.advice, browser.history)
        VStack(spacing: 0) {
            BelowTitle()
            VStack(spacing: 8) {
                if browser.library.hasList { ListTrouble(browser: browser) }
                if let trouble = history.trouble ?? home.trouble {
                    TroubleBar(words: "\(trouble.words)\(home.hasRead ? " This is what was known before." : "")", browser: browser) { await browser.reread() }
                }
                Said(rows: needs + advice, agent: nil, browser: browser)
            }
            .padding(.horizontal, 12)
            if !browser.library.hasList {
                NoListYet(browser: browser).frame(maxHeight: .infinity)
            } else if browser.isEmpty {
                Spacer()
            } else {
                List(selection: $home.chosen) {
                    Section("Needs you") {
                        if !needs.isEmpty { rows(needs) } else { nothing }
                    }
                    if home.hasRead, home.trouble == nil, !browser.library.historyAgents.isEmpty { advised(advice) }
                }
                .listStyle(.inset)
                .scrollContentBackground(.hidden)
                .accessibilityLabel("What needs you, and advice")
                .focused($isFocused)
                .onAppear { isFocused = true }
                .onKeyPress(.return) {
                    guard let row = home.row else { return .ignored }
                    browser.open(row)
                    return .handled
                }
            }
        }
        .background(Color("Page"))
        .navigationTitle("Home")
        .navigationSubtitle("")
    }

    @ViewBuilder private var nothing: some View {
        if !home.hasRead {
            if home.trouble == nil { Text("Looking…").foregroundStyle(.secondary) }
        } else if home.trouble == nil, browser.history.trouble == nil {
            Label { Text("Nothing needs you") } icon: { Image(systemName: "checkmark.circle").foregroundStyle(.green) }
        }
    }

    @ViewBuilder private func advised(_ advice: [Home.Item]) -> some View {
        let held = home.advised?.leftOut ?? []
        if home.advised == nil {
            Section("Advice") {
                Text(browser.activity.isCounting ? "Counting how often skills were used. The first time can take minutes." : "Looking…").font(.callout).foregroundStyle(.secondary)
            }
        } else if !advice.isEmpty || !held.isEmpty || home.advised?.counted == nil {
            Section("Advice") {
                if home.advised?.counted == nil {
                    Text(home.remark.trimmingCharacters(in: .whitespacesAndNewlines)).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                }
                rows(home.showsAll ? advice : Array(advice.prefix(Self.first)))
                if advice.count > Self.first {
                    Button(home.showsAll ? "Show the First \(Self.first)" : "Show All \(advice.count.formatted())") { home.showsAll.toggle() }.controlSize(.small)
                }
                if !held.isEmpty { HeldBack(held: held) }
            }
        }
    }

    private func rows(_ items: [Home.Item]) -> some View {
        ForEach(items) { HomeRow(item: $0, browser: browser, isWhole: home.chosen == $0.id).padding(.vertical, 4) }
    }
}

/// What the last press on this page did, Home or that of an agent, and what was said about one whose row is gone.
struct Said: View {
    let rows: [Home.Item]
    /// Nothing on Home.
    let agent: Agent.ID?
    let browser: Browser

    private func isHere(_ place: Library.Place) -> Bool {
        if case .offer(_, let pressed) = place { browser.library.page(of: pressed) == agent } else { false }
    }
    private var note: Library.Note? {
        if let note = browser.library.note, isHere(note.place) { note } else { nil }
    }
    private var gone: [Library.Place] {
        let places = Set(rows.flatMap { $0.places(on: agent) })
        return browser.library.complaints.keys.filter { isHere($0) && !places.contains($0) }.sorted { "\($0)" < "\($1)" }
    }
    var isEmpty: Bool { note == nil && gone.isEmpty }

    var body: some View {
        let library = browser.library
        if let note {
            HStack(alignment: .firstTextBaseline) {
                Text(note.words).font(.callout).foregroundStyle(.secondary)
                Spacer(minLength: 8)
                if library.newest == note.place { Button("Undo") { browser.undo() }.controlSize(.small).disabled(library.isBusy) }
            }
            .padding(.vertical, 6)
            .onChange(of: note.words, initial: true) { AccessibilityNotification.Announcement(note.words).post() }
        }
        ForEach(gone, id: \.self) { place in
            if let complaint = library.complaints[place] {
                VStack(alignment: .leading, spacing: 4) { Complained(complaint: complaint, library: library, history: browser.history) }.frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }
}

/// The skills that the program advises nothing for, by its reason.
private struct HeldBack: View {
    let held: [Advised.Held]
    @State private var isOpen = false

    var body: some View {
        let count = held.reduce(0) { $0 + $1.names.count }
        VStack(alignment: .leading, spacing: 6) {
            Button { isOpen.toggle() } label: {
                HStack(spacing: 6) {
                    Image(systemName: "chevron.right").font(.caption.weight(.semibold)).rotationEffect(.degrees(isOpen ? 90 : 0))
                    Text("No advice for \(count.formatted()) \(count == 1 ? "skill" : "skills")")
                }
                .contentShape(.rect)
            }
            .buttonStyle(.plain)
            .accessibilityValue(isOpen ? "Open" : "Closed")
            if isOpen {
                ForEach(held, id: \.self) { one in
                    Text("\(one.names.count.formatted()): \(one.why)").textSelection(.enabled).help(one.names.prefix(20).joined(separator: ", ")).padding(.leading, 14)
                }
            }
        }
        .font(.callout)
        .foregroundStyle(.secondary)
    }
}

/// One reason with its skills, one change that did not finish, or one advice.
struct HomeRow: View {
    let item: Home.Item
    let browser: Browser
    /// Whether all names and paths are shown.
    let isWhole: Bool

    static let few = 3

    private var library: Library { browser.library }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            switch item {
            case .change(let change): title(change.words(library.name).title, change.state.title, change.words(library.name).skills)
                if let why = change.why { detail(why) }
            case .need(let problems): need(problems)
            case .advice(let advice):
                name(advice.name, advice.ids.first).fontWeight(.semibold)
                detail(advice.why.prefix(1).uppercased() + advice.why.dropFirst())
            // Its words stand above it.
            case .room: EmptyView()
            }
            // The words are the program's, so nobody knows how long they are.
            ViewThatFits(in: .horizontal) {
                HStack { buttons }
                VStack(alignment: .leading, spacing: 4) { buttons }
            }
            .controlSize(.small)
            ForEach(item.places(on: browser.page?.agent), id: \.self) { place in
                if let complaint = library.complaints[place] { Complained(complaint: complaint, library: library, history: nil) }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(spoken)
    }

    @ViewBuilder private var buttons: some View {
        ForEach(item.ways, id: \.self) { WayButton(way: $0, item: item, about: item.names, browser: browser) }
        if let text = item.prompt { CopyButton(text: text, about: spoken) }
    }

    @ViewBuilder private func need(_ problems: [Problem]) -> some View {
        let named = problems.filter { $0.name != nil }
        let shown = isWhole ? problems : Array(problems.prefix(Self.few))
        title(problems[0].say, problems.count == 1 ? nil : "\(problems.count.formatted()) \(named.isEmpty ? "places" : "skills")", [])
        VStack(alignment: .leading, spacing: 4) {
            ForEach(shown, id: \.self) { problem in
                HStack(alignment: .firstTextBaseline) {
                    if let word = problem.name {
                        VStack(alignment: .leading, spacing: 2) {
                            name(word, problem.ids.first)
                            if let folder = item.twinFolder(problem), !isWhole { Text(folder).font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle).help(folder) }
                        }
                    }
                    if item.ways.isEmpty, problems.count > 1 {
                        Spacer(minLength: 8)
                        ForEach(problem.next, id: \.self) { WayButton(way: $0, item: item, about: [problem.name].compactMap(\.self), folder: item.twinFolder(problem), browser: browser) }.controlSize(.small)
                    }
                }
                if isWhole || problems.count == 1 || problem.name == nil {
                    // The page of a skill has its folder.
                    ForEach(isWhole || problem.ids.isEmpty ? problem.at : [], id: \.self) { Text($0).font(.callout).foregroundStyle(.secondary).lineLimit(isWhole ? nil : 1).truncationMode(.middle).help($0).textSelection(.enabled) }
                    detail(problem.why)
                }
            }
            if shown.count < problems.count { Text("and \((problems.count - shown.count).formatted()) more").foregroundStyle(.secondary) }
        }
        // What only a person can do, as the program says it.
        ForEach(item.ways.filter(\.args.isEmpty), id: \.self) { detail($0.say) }
    }

    private func title(_ words: String, _ side: String?, _ skills: [String]) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline) {
                Text(words).fontWeight(.semibold)
                Spacer(minLength: 8)
                if let side { Text(side).font(.callout).foregroundStyle(.secondary).fixedSize() }
            }
            ForEach(skills.prefix(isWhole ? skills.count : Self.few), id: \.self) { name($0, browser.copy($0)) }
            if !isWhole, skills.count > Self.few { Text("and \(skills.count - Self.few) more").foregroundStyle(.secondary) }
        }
    }

    @ViewBuilder private func name(_ word: String, _ skill: Skill.ID?) -> some View {
        if let skill, library.skill(skill) != nil {
            Button(word) { browser.open(skill) }.buttonStyle(.link).lineLimit(1).help("Open this skill")
        } else {
            Text(word).lineLimit(1)
        }
    }

    private func detail(_ words: String) -> some View {
        Text(words).font(.callout).foregroundStyle(.secondary).lineLimit(isWhole ? nil : 3).help(isWhole ? "" : words)
    }

    private var spoken: String {
        switch item {
        case .change(let change): "Not finished: \(change.words(library.name).whole)"
        case .need(let problems): ([problems[0].say] + (problems.count == 1 ? problems.compactMap(\.name) : ["\(problems.count) \(problems[0].name == nil ? "places" : "skills")"])).joined(separator: ", ")
        case .advice(let advice): advice.name
        case .room: "Its list of skills"
        }
    }
}

/// The button of one command that the program offers. While it runs, and while the rows are read again, it rests.
struct WayButton: View {
    let way: Past.Way
    let item: Home.Item
    let about: [String]
    var folder: String?
    let browser: Browser
    @Environment(\.openURL) private var openURL

    var body: some View {
        let library = browser.library
        if way.args.isEmpty {
            if case .need(let problems) = item, let place = problems[0].at.first {
                Button("Open System Settings") { openURL(TroubleBar.settings(for: (place as NSString).expandingTildeInPath)) }
            }
        } else {
            let progress = library.progress(at: item.place(of: way, on: browser.page?.agent))
            Button(progress.map { $0 == .working ? "Still Working" : "Waiting" } ?? way.say) { browser.home.take(way, of: item, about: about) }
                .accessibilityLabel(([way.say] + about + [folder].compactMap(\.self)).joined(separator: ": "))
                .disabled(!library.canChange || browser.home.rests(item) || progress != nil)
        }
    }
}

/// Puts a problem on the clipboard, as a text for a coding agent.
private struct CopyButton: View {
    let text: String
    let about: String
    @State private var copies = 0
    @State private var isCopied = false

    var body: some View {
        Button(isCopied ? "Copied" : "Copy for an Agent") {
            Prompt.copy(text)
            copies += 1
        }
        .help("Copies what is wrong and where, to paste to Claude Code, Codex or another agent")
        .accessibilityLabel("Copy for an agent: \(about)")
        .task(id: copies) {
            guard copies > 0 else { return }
            isCopied = true
            AccessibilityNotification.Announcement("Copied").post()
            try? await Task.sleep(for: .seconds(2))
            if !Task.isCancelled { isCopied = false }
        }
    }
}

/// The buttons of the chosen row of Home, or of the page of an agent, for who has no mouse.
struct HomeCommands: View {
    let browser: Browser
    /// While the person types no key changes anything.
    let isTyping: Bool

    var body: some View {
        let offers = browser.offers
        ForEach(offers, id: \.offer) { item, offer in
            Button(offer.title) { browser.home.take(offer.way, of: item, about: offer.names) }
                // Of several, nobody could tell which one a key does.
                .keyboardShortcut(offers.count == 1 ? KeyboardShortcut(.return, modifiers: .command) : nil)
                .disabled(isTyping || !browser.library.canChange || browser.home.rests(item) || browser.library.progress(at: item.place(of: offer.way, on: browser.page?.agent)) != nil)
        }
        if browser.page == .all {
            if let text = browser.home.row?.prompt { Button("Copy for an Agent") { Prompt.copy(text) }.keyboardShortcut("c", modifiers: [.command, .shift]) }
            if browser.home.row == nil { Button("Choose One in Home") {}.disabled(true) }
        } else if offers.isEmpty {
            Button("Nothing to Do Here") {}.disabled(true)
        }
    }
}

extension Prompt {
    static func copy(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }
}
