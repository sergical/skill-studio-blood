import SwiftUI

struct SkillListColumn: View {
    @Bindable var browser: Browser
    @FocusState private var focus: Part?

    private enum Part { case filter, list }

    private var library: Library { browser.library }

    var body: some View {
        let shown = browser.shown
        ScrollViewReader { scroll in
            List(shown, selection: $browser.chosen) { skill in
                SkillRow(skill: skill, isSure: !library.unsure.contains(skill.id)).listRowSeparator(.hidden)
            }
            .scrollContentBackground(.hidden)
            .accessibilityLabel("Skills")
            .focused($focus, equals: .list)
            .onChange(of: browser.chosen) { _, chosen in
                if focus == .filter, let chosen { scroll.scrollTo(chosen) }
            }
        }
        .background(Color("Page"))
        .overlay { if shown.isEmpty { empty } }
        .safeAreaInset(edge: .top, spacing: 0) {
            VStack(spacing: 8) {
                FilterField(words: $browser.filter)
                    .focused($focus, equals: .filter)
                    .onKeyPress(.downArrow) { step(1) }
                    .onKeyPress(.upArrow) { step(-1) }
                    .onKeyPress(.escape) { leaveFilter() }
                    .onSubmit { focus = .list }
                if let trouble = library.trouble, let read = library.read {
                    TroubleBar(trouble: trouble, read: read, library: library)
                }
                if !library.unread.isEmpty { UnreadBar(unread: library.unread) }
            }
            .padding(.horizontal, 12)
            .padding(.top, 6)
            .padding(.bottom, 6)
            .background(Color("Page"))
        }
        .navigationTitle(title)
        .navigationSubtitle(library.read == nil ? "" : shown.count == library.skills.count ? "\(shown.count) skills" : "\(shown.count) of \(library.skills.count) skills")
        .onChange(of: browser.filterCalls) { focus = .filter }
        .onChange(of: library.read == nil, initial: true) { focus = .list }
    }

    private var title: String {
        switch browser.shelf {
        case .all: "Skills"
        case .want(let want): want.title
        case .agent(let id): library.agents.first { $0.id == id }?.name ?? id
        }
    }

    @ViewBuilder private var empty: some View {
        if let trouble = library.trouble, library.read == nil {
            ContentUnavailableView {
                Label("Your skills could not be read", systemImage: "exclamationmark.triangle")
            } description: {
                Text(trouble.words)
            } actions: {
                Button("Try Again") { Task { await browser.start() } }
            }
        } else if !browser.filter.isEmpty {
            ContentUnavailableView.search(text: browser.filter)
        } else if library.read != nil {
            ContentUnavailableView("No skills here", systemImage: "square.stack.3d.up")
        }
    }

    private func step(_ by: Int) -> KeyPress.Result {
        browser.step(by)
        return .handled
    }

    /// The first Escape clears the words, the next one goes back to the list.
    private func leaveFilter() -> KeyPress.Result {
        if browser.filter.isEmpty { focus = .list } else { browser.filter = "" }
        return .handled
    }
}

private struct SkillRow: View {
    let skill: Skill
    let isSure: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(skill.name).fontWeight(.medium).lineLimit(1)
                Spacer(minLength: 0)
                // Automatic is how almost every skill stands, so only the others are marked.
                if let mark { Text(mark.short).font(.caption).foregroundStyle(.secondary).accessibilityLabel(mark.full) }
            }
            Text(skill.about).font(.callout).foregroundStyle(.secondary).lineLimit(1)
        }
        .padding(.vertical, 3)
        .accessibilityElement(children: .combine)
        // Two folders can hold a skill of one name.
        .help(skill.folder)
    }

    private var mark: (short: String, full: String)? {
        if !isSure { return nil }
        return switch skill.all.state {
        case .automatic: nil
        case .ask: ("Ask", "only when I ask")
        case .off: ("Off", "off")
        case .agentOnly: ("Agent", "only the agent may start it")
        case nil: ("Mixed", "differs by agent")
        }
    }
}

private struct FilterField: View {
    @Binding var words: String

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass").foregroundStyle(.secondary).accessibilityHidden(true)
            TextField("Filter skills", text: $words)
                .accessibilityLabel("Filter skills")
                .textFieldStyle(.plain)
            if !words.isEmpty {
                Button("Clear", systemImage: "xmark.circle.fill") { words = "" }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.horizontal, 8)
        .frame(height: 28)
        .background(.quaternary.opacity(0.6), in: .rect(cornerRadius: 7))
    }
}

/// Says that the list is an old one, and why.
private struct TroubleBar: View {
    let trouble: Trouble
    let read: Date
    let library: Library

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange).accessibilityHidden(true)
            Text("\(trouble.words) This is the list from \(read, format: .dateTime.hour().minute()).")
                .font(.callout)
                // Not `fixedSize`: measured at no width it asks for more height than the window has, and all of it slides up.
                .lineLimit(5)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button("Try Again") { Task { await library.look() } }
                .controlSize(.small)
                .disabled(library.isLooking)
        }
        .padding(10)
        .background(.orange.opacity(0.12), in: .rect(cornerRadius: 8))
    }
}

/// Names the folders whose skills are missing from the list.
private struct UnreadBar: View {
    let unread: [SkillList.Unread]

    var body: some View {
        DisclosureGroup {
            ForEach(unread, id: \.path) { one in
                Text("\(one.path): \(one.why)")
                    .foregroundStyle(.secondary)
                    .textSelection(.enabled)
                    .lineLimit(4)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        } label: {
            Text(unread.count == 1 ? "1 folder could not be read" : "\(unread.count) folders could not be read")
        }
        .font(.callout)
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(.quaternary.opacity(0.4), in: .rect(cornerRadius: 8))
    }
}
