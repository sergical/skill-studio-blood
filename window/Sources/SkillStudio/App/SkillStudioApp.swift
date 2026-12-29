import SwiftUI

@main
struct SkillStudioApp: App {
    @State private var browser = Browser(library: Library(program: .bundled))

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
