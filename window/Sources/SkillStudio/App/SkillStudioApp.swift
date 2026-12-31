import SwiftUI

@main
struct SkillStudioApp: App {
    @NSApplicationDelegateAdaptor private var delegate: Delegate

    var body: some Scene {
        let (browser, updates) = (delegate.browser, delegate.updates)
        Window("Skill Studio", id: "main") {
            MainWindow(browser: browser, updates: updates)
                #if MEASURE
                    .onAppear { DispatchQueue.main.async { Measure.windowDrawn() } }
                #endif
        }
        .defaultSize(width: 1180, height: 760)
        .windowToolbarStyle(.unified)
        .commands {
            CommandGroup(after: .appInfo) {
                if updates.isOffered { Button("Check for Updates…") { updates.look() }.disabled(!updates.canLook) }
            }
            CommandGroup(replacing: .appSettings) {
                Button("Settings…") { browser.setup.edit() }
                    .keyboardShortcut(",")
                    .disabled(!browser.setup.isOpen || browser.setup.editing || browser.library.isBusy)
            }
            CommandGroup(replacing: .newItem) {}
            ChangeCommands(browser: browser)
            CommandGroup(after: .textEditing) {
                Button("Filter Skills") { browser.callFilter() }
                    .keyboardShortcut("f")
                    .disabled(!browser.shelf.hasSkills)
                Button("Clear Filters") { browser.filters = Filters() }
                    .keyboardShortcut("f", modifiers: [.command, .shift])
                    .disabled(!browser.shelf.hasSkills || !browser.filters.isOn)
            }
            CommandGroup(before: .sidebar) {
                @Bindable var browser = browser
                Group {
                    Picker("Skills", selection: $browser.wantsGrid) {
                        Text("As List").tag(false).keyboardShortcut("1", modifiers: [.command, .option])
                        Text("As Grid").tag(true).keyboardShortcut("2", modifiers: [.command, .option])
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                    .disabled(browser.shelf.agent != nil)
                    Menu("Filter By") { FilterPickers(browser: browser) }
                    SortPicker(browser: browser)
                }
                .disabled(!browser.shelf.hasSkills)
                Divider()
                Button("Back\(browser.wayBack.map { " to \($0.name)" } ?? "")") { browser.goBack() }
                    .keyboardShortcut("[")
                    .disabled(browser.wayBack == nil)
                Button("Look Again") {
                    Task { await browser.lookAgain() }
                }
                    .keyboardShortcut("r")
                    .disabled(!browser.setup.isOpen || browser.setup.editing)
                Divider()
            }
        }
    }
}

/// Holds what the window shows, because a change goes on after the window is closed.
private final class Delegate: NSObject, NSApplicationDelegate {
    let browser = Browser(library: Library(program: .bundled, shell: ProcessInfo.processInfo.environment["SHELL"] ?? "/bin/zsh"))
    let updates = Updates()

    func applicationDidFinishLaunching(_ note: Notification) { updates.start() }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    /// The app is out of sight at once, and ends when all it started has ended: a change by itself, and the rest is killed.
    func applicationShouldTerminate(_ app: NSApplication) -> NSApplication.TerminateReply {
        let library = browser.library
        if library.stop() { return .terminateNow }
        app.windows.forEach { $0.orderOut(nil) }
        Task {
            await library.stopped()
            app.reply(toApplicationShouldTerminate: true)
        }
        return .terminateLater
    }
}

extension FocusedValues {
    /// Whether the keyboard is in a text field.
    @Entry var isTyping: Bool?
}

/// What changes a skill, or takes a change back. While the person types, Undo and Redo are the field's own, as everywhere, and
/// no key changes anything.
private struct ChangeCommands: Commands {
    let browser: Browser
    @FocusedValue(\.isTyping) private var isTyping

    var body: some Commands {
        CommandGroup(replacing: .undoRedo) {
            Button("Undo") {
                if isTyping == true { NSApp.sendAction(Selector(("undo:")), to: nil, from: nil) } else { browser.undo() }
            }
            .keyboardShortcut("z")
            .disabled(isTyping != true && !browser.library.canUndo)
            Button("Redo") {
                if isTyping == true { NSApp.sendAction(Selector(("redo:")), to: nil, from: nil) } else { browser.redo() }
            }
            .keyboardShortcut("z", modifiers: [.command, .shift])
            .disabled(isTyping != true && !browser.library.canRedo)
        }
        CommandMenu("Skill") {
            ForEach(Array(Want.choices.enumerated()), id: \.element) { at, want in
                Button("\(want.title), for \(browser.showsGrid ? browser.column.map(browser.library.name) ?? "All Agents" : "All Agents")") { browser.press(want) }
                    .keyboardShortcut(KeyEquivalent(Character("\(at + 1)")))
                    .disabled(isTyping == true || !browser.canPress(want))
            }
        }
        // The buttons of the chosen row, for who has no mouse.
        CommandMenu("Change") {
            let change = browser.shelf == .changes ? browser.row : nil
            if browser.page != nil {
                HomeCommands(browser: browser, isTyping: isTyping == true)
            } else if let change, !change.next.isEmpty {
                ForEach(Array(change.next.enumerated()), id: \.element) { at, way in
                    Button(way.say) { browser.history.take(way, of: change) }
                        .keyboardShortcut(at == 0 ? KeyboardShortcut(.return, modifiers: .command) : nil)
                        .disabled(isTyping == true || !browser.library.canChange || browser.history.isResting || browser.library.progress(at: .change(change.id)) != nil)
                }
            } else {
                Button(change == nil ? "Choose One in Changes" : "Nothing Can Be Done With This One") {}.disabled(true)
            }
        }
    }
}
