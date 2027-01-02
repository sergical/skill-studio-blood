import SwiftUI

@main
struct SkillStudioApp: App {
    @NSApplicationDelegateAdaptor private var delegate: Delegate

    var body: some Scene {
        let (browser, updates, settings) = (delegate.browser, delegate.updates, delegate.settings)
        Window("Skill Studio", id: "main") {
            MainWindow(browser: browser, settings: settings)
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
                    .disabled(!browser.setup.isOpen || browser.setup.editing || browser.navigation.managing || browser.isFinding || !browser.library.canMove)
            }
            CommandGroup(replacing: .newItem) {
                Button("Add Skills…") { browser.isAdding = true }
                    .keyboardShortcut("n")
                    .disabled(!browser.setup.isOpen || browser.setup.editing || browser.navigation.managing || browser.isAdding || browser.isFinding || !browser.library.canChange)
            }
            ChangeCommands(browser: browser, settings: settings)
            CommandGroup(replacing: .help) {
                Button("Send Feedback…") { AppSettings.sendFeedback() }
            }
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
                        .id(browser.library.repo)
                    SortPicker(browser: browser)
                }
                .disabled(!browser.shelf.hasSkills)
                Divider()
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
    let updates: Updates
    let settings: AppSettings

    override init() {
        updates = Updates()
        settings = AppSettings(updates: updates)
    }

    /// Before the window is there, so that it never shows in the other colors first.
    func applicationWillFinishLaunching(_ note: Notification) { settings.start() }

    func applicationDidFinishLaunching(_ note: Notification) {
        updates.start()
        Task { await settings.crashes.send() }
        NSEvent.addLocalMonitorForEvents(matching: .otherMouseDown) { [browser] event in
            guard [3, 4].contains(event.buttonNumber), event.window?.isKeyWindow == true,
                  event.window?.sheetParent == nil, event.window?.attachedSheet == nil else { return event }
            let back = event.buttonNumber == 3
            guard back ? browser.canBack : browser.canForward else { return event }
            Task { await browser.travel(back: back) }
            return nil
        }
    }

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
    let settings: AppSettings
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
        CommandMenu("Go") {
            // Also while the person types: it changes nothing.
            Button("Find Anything…") { browser.isFinding = true }.keyboardShortcut("k").disabled(!browser.canFind)
            Divider()
            Button("Back") { Task { await browser.travel(back: true) } }
                .keyboardShortcut("[").disabled(isTyping == true || !browser.canBack)
            Button("Forward") { Task { await browser.travel(back: false) } }
                .keyboardShortcut("]").disabled(isTyping == true || !browser.canForward)
            Divider()
            RepoMenu(browser: browser).disabled(!browser.canNavigate)
        }
        CommandMenu("Skill") {
            ForEach(Array(Want.choices.enumerated()), id: \.element) { at, want in
                Button("\(want.title), for \(browser.showsGrid ? browser.column.map(browser.library.name) ?? "All Agents" : "All Agents")") { browser.press(want) }
                    .keyboardShortcut(KeyEquivalent(Character("\(at + 1)")))
                    .disabled(isTyping == true || !browser.canPress(want))
            }
            Divider()
            Button("Open in Editor") { browser.reading.map(settings.open) }
                .keyboardShortcut("o")
                .disabled(browser.reading == nil)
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
