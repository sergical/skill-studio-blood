import SwiftUI

/// Skills are added in three steps: where from, which ones, and what they hold. Nothing is written before the last button.
/// The person chooses whether to type a source or to search skills.sh, and one that was found there is read next. What is typed as a source is never sent as words.
/// A text that they have, a whole SKILL.md, is a skill at once.
struct AddSkills: View {
    let browser: Browser

    private enum From { case source, search, text }

    @State private var typed = ""
    @State private var from = From.source
    @State private var query = ""
    @State private var pasted = ""
    /// What skills.sh has for the words that were typed.
    @State private var finds: Finds?
    /// The skills of the source, to choose from.
    @State private var list: Offer?
    @State private var chosen: Set<Offer.Skill.ID> = []
    @State private var words = ""
    /// The chosen ones in full.
    @State private var told: Offered?
    @State private var problem: String?
    /// What is asked for now. Cancel ends it.
    @State private var asking: Task<Void, Never>?
    @State private var isAdding = false
    @State private var isFinding = false
    @FocusState private var isTyping: Bool

    private var isBusy: Bool { asking != nil || isAdding }
    private var source: String { typed.trimmingCharacters(in: .whitespaces) }
    private var wanted: String { query.trimmingCharacters(in: .whitespaces) }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(title).font(.title2).bold()
            if let told { reading(told) } else if let list { choosing(list) } else { start }
            if let problem {
                Text(problem).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                    .onAppear { AccessibilityNotification.Announcement(problem).post() }
            }
            HStack {
                if list != nil || told != nil { Button("Back") { back() }.disabled(isBusy) }
                if isBusy {
                    ProgressView().controlSize(.small)
                    Text(isAdding ? "Adding" : isFinding ? "Asking skills.sh" : "Reading the source").foregroundStyle(.secondary)
                }
                Spacer()
                Button("Cancel") {
                    asking?.cancel()
                    browser.isAdding = false
                }
                .keyboardShortcut(.cancelAction)
                .disabled(isAdding)
                next
            }
        }
        .padding(24)
        .frame(width: 600, height: 540)
        .interactiveDismissDisabled(isAdding)
        .focusedSceneValue(\.isTyping, true)
        .onDisappear { asking?.cancel() }
    }

    private var title: String {
        if let told { return told.offer.skills.count == 1 ? "Add \(told.offer.skills[0].name)?" : "Add \(told.offer.skills.count) skills?" }
        return list.map { "Skills of \($0.source?.name ?? typed)" } ?? "Add Skills"
    }

    // MARK: Where from

    private var start: some View {
        VStack(alignment: .leading, spacing: 8) {
            Picker("Where from", selection: $from) {
                Text("Repo or Folder").tag(From.source)
                Text("Search skills.sh").tag(From.search)
                Text("Paste a Text").tag(From.text)
            }
            .pickerStyle(.segmented)
            .labelsHidden()
            .disabled(isBusy)
            .onChange(of: from) { (problem, isTyping) = (nil, true) }
            Group {
                switch from {
                case .source: TextField("Source", text: $typed, prompt: Text("owner/repo")).accessibilityLabel("Source").textFieldStyle(.roundedBorder)
                case .search: TextField("Words", text: $query, prompt: Text("Words to look for")).accessibilityLabel("Words").textFieldStyle(.roundedBorder)
                case .text: TextEditor(text: $pasted).accessibilityLabel("Text of the skill").font(.body.monospaced()).scrollContentBackground(.hidden).padding(6).background(.quinary, in: .rect(cornerRadius: 6))
                }
            }
            .focused($isTyping)
            .onAppear { isTyping = true }
            .disabled(isBusy)
            if from == .search, let finds { found(finds) } else {
                Text(about).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                if from != .text { Spacer() }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }

    private var about: String {
        switch from {
        case .source: "A repo on GitHub as owner/repo, a folder in one, an https or ssh address of git, or a folder on this Mac. You see what is in it before anything is added."
        case .search: "Your words go to skills.sh when you press Search. You see what is in a skill before it is added."
        case .text: "A whole SKILL.md, with its name and what it is for between two lines of --- at the top."
        }
    }

    private func found(_ finds: Finds) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(finds.skills.isEmpty ? "skills.sh has no skill for \(finds.words)." : finds.words.isEmpty ? "Most installed on skills.sh" : "On skills.sh for \(finds.words)")
                .font(.callout).foregroundStyle(.secondary)
            List(finds.skills) { skill in
                HStack(alignment: .firstTextBaseline) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(skill.name)
                        Text(([skill.source, skill.installs.map { "\($0.formatted()) \($0 == 1 ? "install" : "installs")" }] as [String?]).compactMap(\.self).joined(separator: " · "))
                            .font(.callout).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                        if let note = note(skill.here) { Text(note).font(.callout).foregroundStyle(.orange) }
                    }
                    .accessibilityElement(children: .combine)
                    Spacer()
                    if let address = skill.address {
                        Button("Read…") { read(address, [skill.name]) }.accessibilityLabel("Read \(skill.name) from \(skill.source)")
                    } else {
                        Text("Not in a repo on GitHub").font(.callout).foregroundStyle(.secondary)
                    }
                }
                .listRowSeparator(.hidden)
            }
            .scrollContentBackground(.hidden)
            .accessibilityLabel("Skills on skills.sh")
        }
        .disabled(isBusy)
    }

    // MARK: Which ones

    private func choosing(_ list: Offer) -> some View {
        let shown = list.skills.filter { skill in words.split(separator: " ").allSatisfy { skill.name.localizedStandardContains($0) || skill.about.localizedStandardContains($0) } }
        return VStack(alignment: .leading, spacing: 8) {
            if list.skills.count > 8 { TextField("Filter", text: $words, prompt: Text("Filter")).textFieldStyle(.roundedBorder) }
            List(shown) { skill in
                Toggle(isOn: Binding { chosen.contains(skill.id) } set: { if $0 { chosen.insert(skill.id) } else { chosen.remove(skill.id) } }) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(skill.name)
                        Text(skill.about.isEmpty ? "No description" : skill.about).font(.callout).foregroundStyle(.secondary).lineLimit(2)
                        if let note = note(skill) { Text(note).font(.callout).foregroundStyle(.orange).fixedSize(horizontal: false, vertical: true) }
                    }
                    .padding(.leading, 4)
                }
                .disabled(skill.canAdd == false)
                .listRowSeparator(.hidden)
            }
            .scrollContentBackground(.hidden)
            .accessibilityLabel("Skills of the source")
        }
        .disabled(isBusy)
    }

    private func note(_ skill: Offer.Skill) -> String? {
        if skill.canAdd == false { return skill.why ?? "It cannot be added." }
        return note(skill.here ?? [])
    }

    private func note(_ here: [Offer.Skill.Here]) -> String? {
        if here.isEmpty { return nil }
        return here.contains { $0.isSameSource == true } ? "On this Mac already" : "Another skill of this name is on this Mac"
    }

    // MARK: What they hold

    private func reading(_ told: Offered) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(doubts(told.offer), id: \.self) { Label($0, systemImage: "exclamationmark.triangle").foregroundStyle(.orange).fixedSize(horizontal: false, vertical: true) }
            ScrollView { Text(told.said).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading) }
        }
        .frame(maxHeight: .infinity)
    }

    /// What the person ought to know first. The text below has the lines and the files.
    private func doubts(_ offer: Offer) -> [String] {
        let blocked = offer.skills.compactMap(\.blocked).first.map { [$0] } ?? []
        return blocked + offer.trust.map { doubt in
            switch doubt {
            case .newSource: "You have no skill from \(offer.source?.name ?? "this source") yet. A skill tells your agents what to do, and its scripts run with all your rights."
            case .bareCommit: "This is a commit by its number, which can be from anybody’s copy of the repo."
            case .mayHideCode: "A script may hide the code it runs. The text below names the lines."
            case .notLookedAt: "A script could not be looked at. The text below names it."
            }
        }
    }

    // MARK: Going on

    @ViewBuilder private var next: some View {
        if let told {
            let trusts = !told.offer.trust.isEmpty
            Button("\(trusts ? "Trust and Add" : "Add")\(told.offer.skills.count > 1 ? " \(told.offer.skills.count) Skills" : "")") { add(told) }
                .buttonStyle(.borderedProminent)
                .disabled(told.confirm == nil || isBusy || !browser.library.canChange)
        } else if let list {
            Button("Continue") { read(source, list.skills.filter { chosen.contains($0.id) }.map(\.asked)) }
                .keyboardShortcut(.defaultAction)
                .disabled(chosen.isEmpty || isBusy)
        } else {
            switch from {
            case .source: Button("Continue") { read(source, []) }.keyboardShortcut(.defaultAction).disabled(isBusy || source.isEmpty)
            case .search: Button(wanted.isEmpty ? "Show the Most Installed" : "Search") { find() }.keyboardShortcut(.defaultAction).disabled(isBusy)
            // Return makes a new line in the text, so it presses nothing.
            case .text: Button("Add") { write() }.disabled(isBusy || pasted.isEmpty || !browser.library.canChange)
            }
        }
    }

    private func back() {
        problem = nil
        if told != nil, list != nil { told = nil } else { (told, list, chosen, words) = (nil, nil, [], "") }
    }

    private func find() {
        (problem, isFinding) = (nil, true)
        asking = Task {
            defer { (asking, isFinding) = (nil, false) }
            do throws(Trouble) {
                let answer = try await browser.library.find(wanted)
                if !Task.isCancelled { finds = answer }
            } catch { if !Task.isCancelled { problem = error.words } }
        }
    }

    private func read(_ source: String, _ names: [String]) {
        problem = nil
        asking = Task {
            defer { asking = nil }
            do throws(Trouble) {
                let answer = try await browser.library.offer(source, names)
                guard !Task.isCancelled else { return }
                // One skill, or a folder on this Mac, is told whole at once.
                if names.isEmpty, answer.offer.source != nil, answer.offer.skills.count > 1 { list = answer.offer } else { told = answer }
            } catch { if !Task.isCancelled { problem = error.words } }
        }
    }

    /// The program says what is wrong with a text that is no skill, and writes nothing then.
    private func write() {
        (problem, isAdding) = (nil, true)
        let name = Self.name(in: pasted)
        browser.add(["new", name], [name], text: pasted) { trouble in
            isAdding = false
            if let trouble { problem = trouble } else { browser.isAdding = false }
        }
    }

    /// What the header of a skill calls it. Without one the program answers what a header has to be.
    static func name(in text: String) -> String {
        let lines = text.split(separator: "\n", omittingEmptySubsequences: false).map { $0.trimmingCharacters(in: .whitespaces) }
        let header = lines.first == "---" ? lines.dropFirst().prefix { $0 != "---" } : []
        let name = header.first { $0.hasPrefix("name:") }?.dropFirst(5).trimmingCharacters(in: CharacterSet(charactersIn: " \"'")) ?? ""
        return name.isEmpty || name.hasPrefix("-") ? "skill" : name
    }

    private func add(_ told: Offered) {
        guard let args = told.confirm else { return }
        (problem, isAdding) = (nil, true)
        browser.add(args, told.offer.skills.map(\.name)) { trouble in
            isAdding = false
            if let trouble { problem = trouble } else { browser.isAdding = false }
        }
    }
}
