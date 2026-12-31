import SwiftUI

/// Where a copy of a skill comes from, where the others are, and whether it was used.
struct SkillFacts: View {
    let skill: Skill
    /// Nothing until `show` has told it.
    let page: Page?
    /// What stands in its place until then.
    let missing: String
    let library: Library
    let open: (Skill.ID) -> Void

    @State private var isComparing = false

    var body: some View {
        if let missing = page?.missing, !missing.isEmpty {
            WarningCard {
                ForEach(missing, id: \.self) { need in
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Needs \(need.skill) · \(need.file), line \(need.line)").fontWeight(.semibold)
                        Text(need.why)
                    }
                }
            }
        }
        Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 6) {
            let twins = library.twins(of: skill)
            if !twins.isEmpty {
                row(twins.count == 1 ? "Other copy" : "Other copies") {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(twins) { twin in
                            Button(twin.folder) { open(twin.id) }.buttonStyle(.link).help("Open this copy")
                        }
                        Button("Compare…") { isComparing = true }.controlSize(.small)
                            .sheet(isPresented: $isComparing) { CompareCopies(skill: skill, library: library) }
                    }
                }
            }
            // The rows are there before their words, so that nothing below them jumps.
            row("From") { Text(page.map(source) ?? missing) }
            row("Used") { Text(page.map(used) ?? missing) }
            row("Size") { Text(page.map(size) ?? missing) }
            if let unseen = page?.scripts.notLookedAt, !unseen.isEmpty {
                row("Not looked at") {
                    Text(unseen.map { "\($0.file): \($0.why)" }.joined(separator: "\n")).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .font(.callout)
        .textSelection(.enabled)
    }

    private func row(_ name: String, @ViewBuilder _ value: () -> some View) -> some View {
        GridRow {
            // As wide as the longest of them, so that the words stand at one place from skill to skill.
            Text(name).foregroundStyle(.secondary).frame(minWidth: 84, alignment: .leading)
            value().frame(maxWidth: .infinity, alignment: .leading)
        }
        .accessibilityElement(children: .contain)
    }

    private func source(_ page: Page) -> String {
        guard let sources = page.record.sources else { return "Not known" }
        return sources.isEmpty ? "Made by hand" : sources.formatted(.list(type: .and))
    }

    private func used(_ page: Page) -> String {
        guard let used = page.record.used else { return "Not known" }
        let since = used.since.map { " since \(Order.day($0))" } ?? ""
        guard used.sessions > 0 else { return "No use found\(since)" }
        let agents = used.agents.map(library.name).formatted(.list(type: .and))
        return "In \(used.sessions) \(used.sessions == 1 ? "session" : "sessions") by \(agents)\(used.last.map { ", last on \(Order.day($0))" } ?? "")"
    }

    private func size(_ page: Page) -> String {
        guard let size = page.size else { return "Not known" }
        return "\(size.files) \(size.files == 1 ? "file" : "files"), \(size.bytes.formatted(.byteCount(style: .file)))"
    }
}

/// How the copies of a skill differ, in the lines of the program: - is only in the first, + only in the other.
private struct CompareCopies: View {
    let skill: Skill
    let library: Library

    @Environment(\.dismiss) private var dismiss
    @State private var told: AttributedString?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Copies of \(skill.name)").font(.title2).bold()
            ScrollView {
                if let told {
                    Text(told).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                } else { ProgressView("Comparing…").frame(maxWidth: .infinity) }
            }
            HStack {
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(24)
        .frame(width: 680, height: 520)
        .task {
            do throws(Trouble) { told = Self.drawn(try await library.compare(skill.id)) } catch { told = AttributedString(error.words) }
        }
    }

    static func drawn(_ said: String) -> AttributedString {
        var all = AttributedString()
        for line in said.split(separator: "\n", omittingEmptySubsequences: false) {
            var part = AttributedString(line + "\n")
            part.font = .system(.callout, design: .monospaced)
            // The names of the copies stand at the edge, and lines of a file after four spaces.
            if line.hasPrefix("    - ") || line.hasPrefix("- ") { part.foregroundColor = .red }
            if line.hasPrefix("    + ") || line.hasPrefix("+ ") { part.foregroundColor = .green }
            all += part
        }
        return all
    }
}

/// Which agents refuse this copy, for what, and what to write instead.
struct FaultsCard: View {
    let skill: Skill
    let faults: [Skill.Header.Fault]
    let library: Library

    var body: some View {
        WarningCard {
            ForEach(faults, id: \.self) { fault in
                VStack(alignment: .leading, spacing: 4) {
                    Text("\(fault.agents.map(library.name).formatted(.list(type: .and))) cannot load this skill: SKILL.md, line \(fault.line)").fontWeight(.semibold)
                    Text("\(fault.why.prefix(1).localizedUppercase)\(fault.why.dropFirst()).")
                    Text(fault.toDo)
                }
            }
            Button("Mend…") { library.plan(.mend, for: [skill], at: .page(skill.id)) }.disabled(!library.canChange)
        }
    }
}

/// The scripts a person should read before an agent runs them.
struct HidingCard: View {
    let scripts: [Page.Scripts.Hiding]

    var body: some View {
        WarningCard {
            ForEach(scripts, id: \.self) { script in
                VStack(alignment: .leading, spacing: 4) {
                    Text("\(script.file), line \(script.line)").fontWeight(.semibold)
                    Text(script.why)
                }
            }
        }
    }
}

private struct WarningCard<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange).accessibilityLabel("Warning")
            VStack(alignment: .leading, spacing: 12) { content }
                .font(.callout)
                .textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
        .background(.orange.opacity(0.1), in: .rect(cornerRadius: 10))
    }
}
