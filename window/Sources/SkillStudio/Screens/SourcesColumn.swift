import SwiftUI

/// Where the skills are from, those with something newer first.
struct SourcesColumn: View {
    @Bindable var browser: Browser
    @FocusState private var isFocused: Bool

    var body: some View {
        @Bindable var sources = browser.sources
        VStack(spacing: 0) {
            HStack {
                Text(said).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                Spacer()
                if sources.isLooking { ProgressView().controlSize(.small) }
                Button("Look Now") { Task { await sources.look() } }.help("Look for newer versions").controlSize(.small).disabled(sources.isLooking)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            if let trouble = sources.trouble ?? sources.newerTrouble {
                TroubleBar(words: trouble.words, browser: browser) { await browser.sources.read(); await browser.sources.look() }
                    .padding(.horizontal, 12)
                    .padding(.bottom, 6)
            }
            List(sources.all, selection: $sources.chosen) { source in
                SourceRow(source: source, newer: sources.newer(of: source).count, library: browser.library)
                    .listRowSeparator(.hidden)
            }
            .accessibilityLabel("Sources")
            .focused($isFocused)
            .onAppear { isFocused = true }
            .scrollContentBackground(.hidden)
            .overlay {
                if sources.hasRead, sources.all.isEmpty {
                    ContentUnavailableView("No sources", systemImage: "shippingbox", description: Text("Skills that you add from a repo or a plugin will have their source here."))
                }
            }
        }
        .background(Color("Page"))
        .navigationTitle("Sources")
        .navigationSubtitle(sources.all.isEmpty ? "" : "\(sources.all.count) \(sources.all.count == 1 ? "source" : "sources")")
        .task(id: browser.library.moment) { await browser.sources.read() }
    }

    private var said: String {
        let sources = browser.sources
        if sources.isLooking { return "Asking the sources" }
        guard let newer = sources.newer, let at = sources.checked else { return "Not asked yet" }
        let when = at.formatted(date: Calendar.current.isDateInToday(at) ? .omitted : .abbreviated, time: .shortened)
        return "\(newer.newer == 0 ? "Nothing newer" : "\(newer.newer) \(newer.newer == 1 ? "skill has" : "skills have") a newer version"), as of \(when)"
    }
}

private struct SourceRow: View {
    let source: Source
    let newer: Int
    let library: Library

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(alignment: .firstTextBaseline) {
                Text(source.name).lineLimit(1).truncationMode(.middle).help(source.name)
                Spacer(minLength: 8)
                if newer > 0 { Text("\(newer) newer").font(.callout).foregroundStyle(.tint).fixedSize() }
            }
            Text(([source.by, source.skills.map { _ in "\(source.here.count) \(source.here.count == 1 ? "skill" : "skills")" }, source.repo.map(library.label)] as [String?]).compactMap(\.self).joined(separator: " · "))
                .font(.callout).foregroundStyle(.secondary).lineLimit(1)
        }
        .padding(.vertical, 3)
        .accessibilityElement(children: .combine)
    }
}

/// One source: what is here from it, how that stands to what it has now, and an update or a removal of all of it.
struct SourcePage: View {
    let source: Source
    let browser: Browser

    var body: some View {
        let (library, sources) = (browser.library, browser.sources)
        let place = Library.Place.source(source.id)
        let state = sources.state(of: source)
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 6) {
                    Text(source.name).font(.system(size: 24, weight: .semibold)).accessibilityAddTraits(.isHeader)
                    Text(source.by).foregroundStyle(.secondary)
                    if let address = source.address {
                        if address.hasPrefix("https://"), let link = URL(string: address) { Link(address, destination: link) } else { Text(address).foregroundStyle(.secondary) }
                    }
                }
                .textSelection(.enabled)
                VStack(alignment: .leading, spacing: 6) {
                    if source.isOurs {
                        HStack(spacing: 8) {
                            Button("Update…") { library.plan(.update, for: source) }.disabled(source.address == nil)
                            Button("Remove…") { library.plan(.remove, for: source) }.disabled(source.here.isEmpty || !sources.isClear(source))
                            if let progress = library.progress(at: place) {
                                ProgressView().controlSize(.small)
                                Text(progress == .working ? "Still working" : "Waiting").font(.callout).foregroundStyle(.secondary)
                            }
                        }
                        .disabled(!library.canChange || library.progress(at: place) != nil)
                    } else {
                        Text("Only its agent updates and removes what this brings.").font(.callout).foregroundStyle(.secondary)
                    }
                    SaidAtSwitch(place: place, library: library, history: browser.history)
                    if let why = state?.why { Text(why).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true).textSelection(.enabled) }
                }
                Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 6) {
                    fact("For", source.repo.map(library.label) ?? "Every folder")
                    if let pin = source.at.pin { fact("Follows", pin) }
                    if let version = source.at.version { fact("Version", version) }
                    if let commit = source.at.commit { fact("Commit", String(commit.prefix(7))) }
                }
                .font(.callout)
                .textSelection(.enabled)
                skills(state?.skills ?? [])
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
        .background(Color("Page"))
    }

    private func fact(_ name: String, _ value: String) -> some View {
        GridRow {
            Text(name).foregroundStyle(.secondary).frame(minWidth: 84, alignment: .leading)
            Text(value).frame(maxWidth: .infinity, alignment: .leading)
        }
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private func skills(_ states: [Newer.One]) -> some View {
        if source.skills == nil {
            Text("It is not known which skills it has.").foregroundStyle(.secondary)
        } else if !source.here.isEmpty {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(source.here, id: \.self) { held in
                    let one = states.first { $0.name == held.name }
                    let row = browser.library.skills.first { skill in held.folders?.contains(skill.path) == true }
                    HStack(alignment: .firstTextBaseline) {
                        if let row { Button(held.name) { browser.open(row.id) }.buttonStyle(.link) } else { Text(held.name) }
                        Spacer()
                        Text(words(one)).font(.callout).foregroundStyle(one?.state == .newer ? AnyShapeStyle(.tint) : AnyShapeStyle(.secondary)).help(one?.why ?? "")
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 8)
                    .accessibilityElement(children: .contain)
                    if held != source.here.last { Divider().padding(.leading, 16) }
                }
            }
            .card()
        }
    }

    private func words(_ one: Newer.One?) -> String {
        let state: String? = switch one?.state {
        case .same: "Newest version"
        case .newer: "Newer version"
        case .gone: "No longer in the source"
        case nil: browser.sources.newer == nil ? nil : "Not known"
        }
        return [one?.edited == true ? "Edited here" : nil, state].compactMap(\.self).joined(separator: " · ")
    }
}
