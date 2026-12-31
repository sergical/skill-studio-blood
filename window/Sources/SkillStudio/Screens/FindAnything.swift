import SwiftUI

/// Cmd-K: words, and below them what they lead to. The keyboard stays in the field; the arrows choose and Return goes there.
struct FindAnything: View {
    /// Goes there once this sheet is gone, as the way may open another one.
    let go: (Palette.Row) -> Void

    @State private var palette: Palette
    @State private var words = ""
    @State private var chosen: Palette.Row.ID?
    @FocusState private var isTyping: Bool
    @Environment(\.dismiss) private var dismiss

    private static let most = 60

    init(palette: Palette, go: @escaping (Palette.Row) -> Void) {
        self.go = go
        _palette = State(initialValue: palette)
        _chosen = State(initialValue: palette.rows.first?.id)
    }

    var body: some View {
        let all = palette.found(words)
        let rows = Array(all.prefix(Self.most))
        VStack(spacing: 0) {
            HStack(spacing: 10) {
                Image(systemName: "magnifyingglass").foregroundStyle(.secondary).accessibilityHidden(true)
                TextField("Find a skill, a place or an action", text: $words)
                    .textFieldStyle(.plain)
                    .font(.title3)
                    .accessibilityLabel("Find anything")
                    .focused($isTyping)
                    .onSubmit { if let row = rows.first(where: { $0.id == chosen }) { take(row) } }
                    .onKeyPress(.upArrow, phases: [.down, .repeat]) { _ in step(-1, rows) }
                    .onKeyPress(.downArrow, phases: [.down, .repeat]) { _ in step(1, rows) }
            }
            .padding(.horizontal, 16)
            .frame(height: 48)
            Divider()
            ScrollViewReader { scroll in
                ScrollView {
                    LazyVStack(spacing: 0) {
                        ForEach(rows) { row in
                            Button { take(row) } label: { line(row) }
                                .buttonStyle(.plain)
                                .accessibilityLabel([row.title, row.detail, row.kind.rawValue].filter { !$0.isEmpty }.joined(separator: ", "))
                                .accessibilityAddTraits(row.id == chosen ? .isSelected : [])
                        }
                        if rows.isEmpty { Text("Nothing has these words").foregroundStyle(.secondary).padding(.top, 40) }
                        if all.count > rows.count {
                            Text("\((all.count - rows.count).formatted()) more. Type more to find them.").font(.callout).foregroundStyle(.secondary).padding(10)
                        }
                    }
                    .padding(6)
                }
                .onChange(of: chosen) { if let chosen { scroll.scrollTo(chosen) } }
            }
        }
        .frame(width: 580, height: 420)
        .background(Color("Page"))
        .focusedSceneValue(\.isTyping, true)
        .onAppear { isTyping = true }
        .onChange(of: words) { chosen = palette.found(words).first?.id }
        .onExitCommand { dismiss() }
    }

    private func line(_ row: Palette.Row) -> some View {
        HStack(spacing: 10) {
            Group { if row.kind == .agent { AgentLogo(agent: row.mark) } else { Image(systemName: row.symbol) } }
                .foregroundStyle(.secondary).frame(width: 20).accessibilityHidden(true)
            Text(row.title).lineLimit(1).layoutPriority(1)
            Text(row.detail).font(.callout).foregroundStyle(.secondary).lineLimit(1)
            Spacer(minLength: 8)
            Text(row.kind.rawValue).font(.callout).foregroundStyle(.secondary).fixedSize()
        }
        .padding(.horizontal, 10)
        .frame(height: 32)
        .background(row.id == chosen ? AnyShapeStyle(.quaternary) : AnyShapeStyle(.clear), in: .rect(cornerRadius: 6))
        .contentShape(.rect)
    }

    private func step(_ by: Int, _ rows: [Palette.Row]) -> KeyPress.Result {
        guard !rows.isEmpty else { return .handled }
        let now = rows.firstIndex { $0.id == chosen } ?? -1
        let row = rows[min(max(now + by, 0), rows.count - 1)]
        chosen = row.id
        AccessibilityNotification.Announcement("\(row.title), \(row.kind.rawValue)").post()
        return .handled
    }

    private func take(_ row: Palette.Row) {
        go(row)
        dismiss()
    }
}
