import SwiftUI

@main
struct SkillStudioApp: App {
    @State private var browser = Browser(
        library: Library(program: .bundled, shell: ProcessInfo.processInfo.environment["SHELL"] ?? "/bin/zsh"))

    var body: some Scene {
        Window("Skill Studio", id: "main") {
            MainWindow(browser: browser)
                #if MEASURE
                    .onAppear { DispatchQueue.main.async { Measure.windowDrawn() } }
                #endif
        }
        .defaultSize(width: 1180, height: 760)
        .windowToolbarStyle(.unified)
        .commands {
            CommandGroup(replacing: .newItem) {}
            UndoCommands(browser: browser)
            CommandGroup(after: .textEditing) {
                Button("Filter Skills") { browser.callFilter() }
                    .keyboardShortcut("f")
            }
            CommandGroup(before: .sidebar) {
                Button("Look Again") { Task { await browser.library.look() } }
                    .keyboardShortcut("r")
                Divider()
            }
            CommandMenu("Skill") {
                ForEach(Array(Want.choices.enumerated()), id: \.element) { at, want in
                    Button("\(want.title), for All Agents") { browser.press(want) }
                        .keyboardShortcut(KeyEquivalent(Character("\(at + 1)")))
                        .disabled(!browser.canPress(want))
                }
            }
        }
    }
}

extension FocusedValues {
    /// Whether the keyboard is in a text field.
    @Entry var isTyping: Bool?
}

/// Undo takes back the newest change to a skill. While the person types, it is the field's own, as everywhere.
private struct UndoCommands: Commands {
    let browser: Browser
    @FocusedValue(\.isTyping) private var isTyping

    var body: some Commands {
        CommandGroup(replacing: .undoRedo) {
            Button("Undo") {
                if isTyping == true { NSApp.sendAction(Selector(("undo:")), to: nil, from: nil) } else { browser.undo() }
            }
            .keyboardShortcut("z")
            .disabled(isTyping != true && !browser.library.canUndo)
            Button("Redo") { NSApp.sendAction(Selector(("redo:")), to: nil, from: nil) }
                .keyboardShortcut("z", modifiers: [.command, .shift])
                .disabled(isTyping != true)
        }
    }
}
