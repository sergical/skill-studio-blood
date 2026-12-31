// Drives the open window through the Mac's accessibility interface, the one VoiceOver uses. It moves no pointer.
//   ax PID tree                     every control: role, name, value, state
//   ax PID names LIST.json          scrolls through all rows and compares names, folders of twins and states with `list --json`
//   ax PID open NAME [N]            chooses the Nth row of this name, 1 without it
//   ax PID pick NAME NAME...       chooses these rows together
//   ax PID shelf NAME               chooses a row of the sidebar
//   ax PID button NAME              presses a button of the page
//   ax PID type NAME WORDS          writes words into a text field, as dictation does
//   ax PID toggle NAME              presses a checkbox or switch
//   ax PID menu NAME                presses an item of the menu bar, such as Undo
//   ax PID menu-absent NAME         fails if a menu offers the item
//   ax PID state "Codex"            prints a switch
//   ax PID press "Codex" "Off"      presses one part of a switch, and prints the switch before and after
//   ax PID choose "Codex in this repo" "Off"  presses a switch that needs confirmation
//   ax PID popup "Colors" "Dark"     chooses from a button that opens a list
//   ax PID page-scroll middle|read  sets or reads the scroll position on a long skill page
//   ax PID copy FROM TO             selects the text from one phrase to another, presses Cmd+C, prints what
//                                   the clipboard got, and puts the old clipboard back
//   ax PID keys                     arrows, Cmd+F, Cmd+1/2/3 while the filter has the keyboard, Escape, and the three again
//   ax PID find WORDS [N]           Cmd+K, the words, down N times, Return
//   ax PID undo                     Undo and Redo after a press on Codex, and both while words are typed into the filter
//   ax PID follow SKILL.md          edits the file of the chosen skill ten times, as editors save, and says when its row and
//                                   its page had it, and whether scroll place, choice and keyboard stayed
//   ax PID scroll                   how long the list takes to answer while it is scrolled
import AppKit
import ApplicationServices

setvbuf(stdout, nil, _IOLBF, 0)
guard AXIsProcessTrusted() else { print("This terminal may not use the accessibility interface."); exit(2) }
let args = CommandLine.arguments
let pid = pid_t(args[1])!
let app = AXUIElementCreateApplication(pid)

func get(_ e: AXUIElement, _ name: String) -> CFTypeRef? {
    var v: CFTypeRef?
    return AXUIElementCopyAttributeValue(e, name as CFString, &v) == .success ? v : nil
}
func text(_ e: AXUIElement, _ name: String) -> String { get(e, name).map { "\($0)" } ?? "" }
func kids(_ e: AXUIElement) -> [AXUIElement] { get(e, kAXChildrenAttribute) as? [AXUIElement] ?? [] }
/// The rows of a long list are alike, so only the first ones are looked at.
let rowsSeen = 14
func all(_ e: AXUIElement, _ depth: Int = 0, _ visit: (AXUIElement, Int) -> Void) {
    visit(e, depth)
    var rows = 0
    for k in kids(e) {
        if text(k, kAXRoleAttribute) == "AXRow" { rows += 1; if rows > rowsSeen { continue } }
        all(k, depth + 1, visit)
    }
}
func name(_ e: AXUIElement) -> String { let t = text(e, kAXTitleAttribute); return t.isEmpty ? text(e, kAXDescriptionAttribute) : t }
func find(_ root: AXUIElement, _ match: (AXUIElement) -> Bool) -> AXUIElement? {
    if match(root) { return root }
    if text(root, kAXRoleAttribute) == "AXOutline" { return nil }
    for k in kids(root) { if let f = find(k, match) { return f } }
    return nil
}
/// Keys go only to this app, and only while it is in front; then the app from before comes back.
let was = NSWorkspace.shared.frontmostApplication
func front() {
    AXUIElementSetAttributeValue(app, kAXFrontmostAttribute as CFString, kCFBooleanTrue)
    usleep(400_000)
}
func back() { was?.activate() }
func key(_ code: CGKeyCode, _ flags: CGEventFlags = []) {
    for down in [true, false] {
        let e = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: down)!
        e.flags = flags
        e.postToPid(pid)
    }
    usleep(150_000)
}
/// The list has only the windows of the desktop that is in front. While another app fills the screen, the main one is found by itself.
guard let window = (get(app, kAXWindowsAttribute) as? [AXUIElement])?.first ?? get(app, kAXMainWindowAttribute).map({ $0 as! AXUIElement }) else {
    print("There is no window."); exit(1)
}
/// Waits for it: a page that was just opened has no tree yet.
func group(_ who: String) -> AXUIElement {
    for _ in 0..<40 {
        if let found = find(window, { text($0, kAXRoleAttribute) == "AXRadioGroup" && name($0) == who }) { return found }
        usleep(50_000)
    }
    print("There is no switch for \(who)."); exit(1)
}
func line(_ g: AXUIElement) -> String {
    name(g) + ": " + kids(g).map { "\(name($0))=\(text($0, kAXValueAttribute))\((get($0, kAXEnabledAttribute) as? Bool) == false ? " (closed)" : "")" }.joined(separator: ", ")
}

let skills = find(window) { text($0, kAXRoleAttribute) == "AXOutline" && name($0) == "Skills" }
func rows() -> [AXUIElement] { kids(skills!).filter { text($0, kAXRoleAttribute) == "AXRow" } }
/// What VoiceOver reads of a row. One that is out of sight has no words until the list is scrolled to it.
func words(_ row: AXUIElement) -> String {
    var out: [String] = []
    all(row) { e, _ in out += [name(e), text(e, kAXValueAttribute)].filter { !$0.isEmpty } }
    return out.joined(separator: ", ")
}

switch args[2] {
case "names":
    struct List: Decodable {
        struct Data: Decodable { var skills: [Skill], unread: [Unread] }
        struct Unread: Decodable { var agents: [String] }
        struct Skill: Decodable { var name: String, about: String, folder: String, all: All, each: [One] }
        struct One: Decodable { var agent: String, loads: Bool, refuses: Bool, state: String? }
        struct All: Decodable { var state: String? }
        var data: Data
    }
    let list = try JSONDecoder().decode(List.self, from: Data(contentsOf: URL(filePath: args[3]))).data
    let (told, doubted) = (list.skills, Set(list.unread.flatMap(\.agents)))
    let bar = get(get(skills!, kAXParentAttribute) as! AXUIElement, kAXVerticalScrollBarAttribute).map { $0 as! AXUIElement }
    var seen: [Int: String] = [:]
    for step in 0...60 where seen.count < rows().count {
        if let bar { AXUIElementSetAttributeValue(bar, kAXValueAttribute as CFString, (Double(step) / 60) as CFNumber) }
        usleep(120_000)
        for (at, row) in rows().enumerated() where seen[at] == nil { let w = words(row); if !w.isEmpty { seen[at] = w } }
    }
    if let bar { AXUIElementSetAttributeValue(bar, kAXValueAttribute as CFString, 0 as CFNumber) }
    var wrong = rows().count == told.count ? 0 : 1
    let marks = ["ask": "only when I ask", "off": "off", "agent-only": "only the agent may start it"]
    let none = ["no agent loads it", "not known for every agent", "differs by agent"]
    /// Automatic has no word of its own in a row.
    func mark(_ skill: List.Skill) -> String? {
        if let state = skill.all.state { return marks[state] }
        let loading = skill.each.filter(\.loads)
        if loading.isEmpty { return skill.each.contains { !$0.refuses && doubted.contains($0.agent) } ? none[1] : none[0] }
        return loading.contains { $0.state == nil } ? none[1] : none[2]
    }
    for (at, skill) in told.enumerated() {
        let has = seen[at] ?? "nothing"
        let isTwin = told.count { $0.name == skill.name } > 1
        let shown = (Array(marks.values) + none).filter { has.contains(", \($0),") }
        let isRight = has.hasPrefix(skill.name + ",") && has.contains(skill.about.isEmpty ? "No description" : skill.about) && (!isTwin || has.hasSuffix(skill.folder))
            && shown == [mark(skill)].compactMap(\.self)
        if !isRight { wrong += 1; print("row \(at + 1) is \(has.debugDescription), and the program has \(skill.name), \(skill.all.state ?? "null"), \(skill.folder)") }
    }
    print("\(rows().count) rows in the window, \(told.count) skills in the list, \(seen.count) rows read, \(wrong) wrong")
    exit(wrong == 0 ? 0 : 1)
case "open":
    let like = args.count > 4 ? Int(args[4])! : 1
    let at = Array(rows().enumerated().filter { words($0.element).hasPrefix(args[3] + ",") })[like - 1].offset
    let bar = get(get(skills!, kAXParentAttribute) as! AXUIElement, kAXVerticalScrollBarAttribute).map { $0 as! AXUIElement }
    // The list only guesses how tall rows out of sight are, so it is scrolled until the row is there.
    func top(_ e: AXUIElement) -> CGFloat {
        var p = CGPoint.zero
        if let v = get(e, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
        return p.y
    }
    let start = top(get(skills!, kAXParentAttribute) as! AXUIElement)
    for step in 0...100 where !(start + 80..<start + 500).contains(top(rows()[at])) {
        guard let bar else { break }
        AXUIElementSetAttributeValue(bar, kAXValueAttribute as CFString, (Double(step) / 100) as CFNumber)
        usleep(20_000)
    }
    AXUIElementSetAttributeValue(rows()[at], kAXSelectedAttribute as CFString, kCFBooleanTrue)
    usleep(500_000)
    print("row \(at + 1): \(words(rows()[at]))")
case "pick":
    let these = args.dropFirst(3).map { name in rows().first { words($0).hasPrefix(name + ",") }! }
    print(AXUIElementSetAttributeValue(skills!, kAXSelectedRowsAttribute as CFString, these as CFArray) == .success ? "chosen" : "not chosen")
    usleep(500_000)
case "shelf":
    var row: AXUIElement?
    all(window) { e, _ in if row == nil, text(e, kAXRoleAttribute) == "AXRow", words(e).hasPrefix(args[3]) { row = e } }
    print(AXUIElementSetAttributeValue(row!, kAXSelectedAttribute as CFString, kCFBooleanTrue) == .success ? "chosen" : "not chosen")
    usleep(500_000)
case "type":
    guard let field = find(window, { ["AXTextField", "AXTextArea"].contains(text($0, kAXRoleAttribute)) && name($0) == args[3] }) else { print("No such field: \(args[3])"); exit(1) }
    AXUIElementSetAttributeValue(field, kAXFocusedAttribute as CFString, kCFBooleanTrue)
    print(AXUIElementSetAttributeValue(field, kAXValueAttribute as CFString, args[4] as CFString) == .success ? "typed" : "not pressed")
case "button", "toggle":
    let roles = args[2] == "toggle" ? ["AXCheckBox", "AXSwitch"] : ["AXButton", "AXLink"]
    var inList: AXUIElement?
    // A list of choices names each by all its words. A button can stand in the row of a list too.
    all(window) { e, _ in if inList == nil, roles.contains(text(e, kAXRoleAttribute)), args[2] == "toggle" ? name(e).hasPrefix(args[3] + ",") : name(e) == args[3] { inList = e } }
    guard let control = inList ?? find(window, { roles.contains(text($0, kAXRoleAttribute)) && name($0) == args[3] }) else {
        print("No such control: \(args[3])"); exit(1)
    }
    print(AXUIElementPerformAction(control, kAXPressAction as CFString) == .success ? "pressed" : "not pressed")
    usleep(500_000)
case "menu", "menu-absent":
    // A newly loaded repo can add menu items after its rows are visible.
    let bar = get(app, kAXMenuBarAttribute) as! AXUIElement
    let start = ContinuousClock.now
    var found: AXUIElement?
    repeat {
        found = find(bar) {
            text($0, kAXRoleAttribute) == "AXMenuItem" && name($0) == args[3] && get($0, kAXEnabledAttribute) as? Bool == true
        }
        if args[2] == "menu-absent" {
            if found != nil { print("Menu still offers \(args[3])"); exit(1) }
            exit(0)
        }
        if found == nil { usleep(50_000) }
    } while found == nil && ContinuousClock.now - start < .seconds(3)
    guard let item = found else { print("No enabled menu item: \(args[3])"); exit(1) }
    print("\(args[3]) is \((get(item, kAXEnabledAttribute) as? Bool) == true ? "open" : "closed"):", AXUIElementPerformAction(item, kAXPressAction as CFString) == .success ? "pressed" : "not pressed")
    usleep(500_000)
case "state": print(line(group(args[3])))
case "tree":
    all(window) { e, depth in
        let words = [name(e), text(e, kAXValueAttribute)].map { String($0.prefix(1024)).replacingOccurrences(of: "\n", with: "⏎") }
        let flags = [("selected", kAXSelectedAttribute), ("focused", kAXFocusedAttribute)].filter { get(e, $0.1) as? Bool == true }.map(\.0)
        let role = text(e, kAXRoleAttribute)
        if words == ["", ""], flags.isEmpty, !["AXOutline", "AXTextField", "AXTextArea"].contains(role) { return }
        let count = role == "AXOutline" ? "\(kids(e).count { text($0, kAXRoleAttribute) == "AXRow" }) rows" : ""
        print(String(repeating: " ", count: depth) + role, words[0].debugDescription, words[1].debugDescription, count, flags.joined(separator: " "))
    }
case "page-scroll":
    let page = find(window) { text($0, kAXRoleAttribute) == "AXScrollArea" && find($0, { text($0, kAXRoleAttribute) == "AXTextArea" }) != nil }!
    let bar = get(page, kAXVerticalScrollBarAttribute) as! AXUIElement
    if args[3] == "middle" {
        AXUIElementSetAttributeValue(bar, kAXValueAttribute as CFString, 0.5 as CFNumber)
        usleep(300_000)
    }
    print(text(bar, kAXValueAttribute))
case "choose":
    // A choice that needs confirmation opens a sheet, leaving the switch where it was.
    let part = kids(group(args[3])).first { name($0) == args[4] }!
    // Of one that changes what is below it macOS says that it failed, so then the switch itself tells.
    guard AXUIElementPerformAction(part, kAXPressAction as CFString) == .success || text(kids(group(args[3])).first { name($0) == args[4] }!, kAXValueAttribute) == "1" else { exit(1) }
case "popup":
    // Its name is a text beside it.
    func label(_ e: AXUIElement) -> String { get(e, kAXTitleUIElementAttribute).map { text($0 as! AXUIElement, kAXValueAttribute) } ?? name(e) }
    guard let button = find(window, { text($0, kAXRoleAttribute) == "AXPopUpButton" && label($0) == args[3] }) else { print("No such list: \(args[3])"); exit(1) }
    // The list comes a moment later, and not at all while the one before still closes.
    var there: AXUIElement?
    let start = ContinuousClock.now
    while there == nil, ContinuousClock.now - start < .seconds(3) {
        AXUIElementPerformAction(button, kAXPressAction as CFString)
        usleep(500_000)
        there = find(button) { text($0, kAXRoleAttribute) == "AXMenuItem" && name($0) == args[4] }
    }
    guard let item = there else { print("No such choice: \(args[4])"); exit(1) }
    print(AXUIElementPerformAction(item, kAXPressAction as CFString) == .success ? "chosen" : "not chosen")
    usleep(300_000)
case "press":
    print("before  " + line(group(args[3])))
    let part = kids(group(args[3])).first { name($0) == args[4] }!
    let old = line(group(args[3]))
    let start = ContinuousClock.now
    let done = AXUIElementPerformAction(part, kAXPressAction as CFString)
    // A refused one never moves.
    while line(group(args[3])) == old, ContinuousClock.now - start < .seconds(3) { usleep(10_000) }
    let took = Int((ContinuousClock.now - start) / .milliseconds(1))
    print("after   " + line(group(args[3])) + "   (press: \(done == .success ? "accepted" : "error \(done.rawValue)"), \(took) ms)")
    print("all     " + line(group("All agents")))
case "copy":
    front()
    let area = find(window) { text($0, kAXRoleAttribute) == "AXTextArea" }!
    let whole = text(area, kAXValueAttribute) as NSString
    let a = whole.range(of: args[3]), b = whole.range(of: args[4])
    var range = CFRange(location: a.location, length: NSMaxRange(b) - a.location)
    AXUIElementSetAttributeValue(area, kAXFocusedAttribute as CFString, kCFBooleanTrue)
    print("select:", AXUIElementSetAttributeValue(area, kAXSelectedTextRangeAttribute as CFString, AXValueCreate(.cfRange, &range)!) == .success)
    usleep(200_000)
    let board = NSPasteboard.general
    let old = (board.pasteboardItems ?? []).map { item in
        let copy = NSPasteboardItem()
        for t in item.types { if let d = item.data(forType: t) { copy.setData(d, forType: t) } }
        return copy
    }
    let before = board.changeCount
    key(8, .maskCommand)
    back()
    guard board.changeCount != before else { print("Copy put nothing on the clipboard"); exit(1) }
    print(board.string(forType: .string) ?? "no plain text")
    if let rtf = board.data(forType: .rtf), let s = NSAttributedString(rtf: rtf, documentAttributes: nil) {
        s.enumerateAttributes(in: NSRange(location: 0, length: s.length)) { at, r, _ in
            let bold = (at[.font] as? NSFont)?.fontDescriptor.symbolicTraits.contains(.bold) == true
            if bold || at[.link] != nil { print("  rich: \((s.string as NSString).substring(with: r).debugDescription) \(bold ? "bold" : "") \(at[.link].map { "link \($0)" } ?? "")") }
        }
    }
    board.clearContents()
    board.writeObjects(old)
case "keys":
    front()
    func say(_ what: String) {
        let list = kids(find(window) { text($0, kAXRoleAttribute) == "AXOutline" && name($0) == "Skills" }!)
        let row = list.first { get($0, kAXSelectedAttribute) as? Bool == true }
        var words = ""
        if let row { all(row) { e, _ in words += name(e) + text(e, kAXValueAttribute) } }
        let focus = get(app, kAXFocusedUIElementAttribute).map { text($0 as! AXUIElement, kAXRoleAttribute) } ?? "none"
        let field = text(find(window) { text($0, kAXRoleAttribute) == "AXTextField" }!, kAXValueAttribute)
        print(what.padding(toLength: 22, withPad: " ", startingAt: 0), "chosen \(words.prefix(24).debugDescription), \(list.count { text($0, kAXRoleAttribute) == "AXRow" }) rows, filter \(field.debugDescription), keyboard in \(focus)")
    }
    say("at the start")
    key(125); key(125); say("down, down")
    key(126); say("up")
    key(3, .maskCommand); say("Cmd+F")
    for k: CGKeyCode in [35, 2, 3] { key(k) }; say("types pdf")
    func numbers() {
        for (at, k) in [(3, 20), (2, 19), (1, 18)] {
            key(CGKeyCode(k), .maskCommand); usleep(500_000)
            print("  Cmd+\(at):", line(group("All agents")))
        }
    }
    numbers()
    key(53); say("Escape")
    key(125); say("down in the filter")
    key(53); say("Escape again")
    key(125); say("down")
    numbers()
    back()
case "find":
    front()
    key(40, .maskCommand)
    usleep(700_000)
    guard let field = find(window, { text($0, kAXRoleAttribute) == "AXTextField" && name($0) == "Find anything" }) else { print("not pressed: Cmd+K opened nothing"); back(); exit(1) }
    AXUIElementSetAttributeValue(field, kAXValueAttribute as CFString, args[3] as CFString)
    usleep(300_000)
    for _ in 0..<(args.count > 4 ? Int(args[4]) ?? 0 : 0) { key(125) }
    if args.last != "stay" { key(36); usleep(700_000) }
    back()
case "undo":
    front()
    func filter() -> String { text(find(window) { text($0, kAXRoleAttribute) == "AXTextField" }!, kAXValueAttribute) }
    AXUIElementPerformAction(kids(group("Codex")).first { name($0) == "Off" }!, kAXPressAction as CFString)
    usleep(600_000)
    print("Off pressed       ", line(group("Codex")))
    key(3, .maskCommand)
    for k: CGKeyCode in [35, 2, 3] { key(k) }
    print("typed             ", filter().debugDescription)
    key(6, .maskCommand); usleep(300_000)
    print("Cmd+Z in the field", filter().debugDescription, line(group("Codex")))
    key(6, [.maskCommand, .maskShift]); usleep(300_000)
    print("Shift+Cmd+Z       ", filter().debugDescription)
    key(53); key(53)
    /// The line under the switch, if there is one.
    func note() -> String { find(window) { text($0, kAXValueAttribute).hasSuffix(": Off") }.map { text($0, kAXValueAttribute) } ?? "" }
    key(6, .maskCommand); usleep(600_000)
    print("Cmd+Z in the list ", line(group("Codex")), note())
    key(6, [.maskCommand, .maskShift]); usleep(600_000)
    print("Shift+Cmd+Z       ", line(group("Codex")), note())
    key(6, .maskCommand); usleep(600_000)
    print("Cmd+Z             ", line(group("Codex")), note())
    back()
case "follow":
    let file = args[3]
    let list = get(skills!, kAXParentAttribute) as! AXUIElement
    let bar = get(list, kAXVerticalScrollBarAttribute) as! AXUIElement
    func chosen() -> AXUIElement { rows().first { get($0, kAXSelectedAttribute) as? Bool == true }! }
    // The page is read from its middle.
    func isBody(_ e: AXUIElement) -> Bool { text(e, kAXRoleAttribute) == "AXTextArea" }
    let page = find(window) { text($0, kAXRoleAttribute) == "AXScrollArea" && find($0, isBody) != nil }!
    AXUIElementSetAttributeValue(get(page, kAXVerticalScrollBarAttribute) as! AXUIElement, kAXValueAttribute as CFString, 0.5 as CFNumber)
    usleep(500_000)
    func top() -> Int {
        var at = CGPoint()
        AXValueGetValue(get(find(window, isBody)!, kAXPositionAttribute) as! AXValue, .cgPoint, &at)
        return Int(at.y)
    }
    func place() -> String {
        let focus = get(app, kAXFocusedUIElementAttribute).map { text($0 as! AXUIElement, kAXRoleAttribute) } ?? "none"
        return "row \(rows().firstIndex(of: chosen()) ?? -1), scrolled to \(text(bar, kAXValueAttribute)), text of the page from \(top()), keyboard in \(focus)"
    }
    let old = try String(contentsOfFile: file, encoding: .utf8)
    let was = place()
    for turn in 1...10 {
        let new = old.replacing(#/description: .*/#, with: "description: Edit \(turn).") + "\nEdit \(turn).\n"
        if turn % 2 == 0 {
            // Over the old one, by a new file with another name.
            try new.write(toFile: file + "~", atomically: false, encoding: .utf8)
            rename(file + "~", file)
        } else {
            let into = FileHandle(forWritingAtPath: file)!
            try into.truncate(atOffset: 0)
            try into.write(contentsOf: Data(new.utf8))
            try into.close()
        }
        let start = ContinuousClock.now
        func wait(_ isSo: () -> Bool) -> String {
            while !isSo() { if ContinuousClock.now - start > .seconds(5) { return "never" }; usleep(3_000) }
            return "\(Int((ContinuousClock.now - start) / .milliseconds(1))) ms"
        }
        let row = wait { words(chosen()).contains("Edit \(turn).") }
        let page = wait { find(window) { text($0, kAXRoleAttribute) == "AXTextArea" && text($0, kAXValueAttribute).contains("Edit \(turn).") } != nil }
        print(turn % 2 == 0 ? "renamed over" : "in its place", "row after \(row), page after \(page)", place() == was ? "" : "BUT now \(place())")
        usleep(UInt32.random(in: 200_000...500_000))
    }
    try old.write(toFile: file, atomically: true, encoding: .utf8)
    print("all the while: \(was)")
case "scroll":
    let list = find(window) { text($0, kAXRoleAttribute) == "AXOutline" && kids($0).count > 100 || text($0, kAXRoleAttribute) == "AXTable" }!
    let area = get(list, kAXParentAttribute) as! AXUIElement
    let bar = get(area, kAXVerticalScrollBarAttribute) as! AXUIElement
    var times: [Double] = []
    for i in 0...300 {
        let t = ContinuousClock.now
        AXUIElementSetAttributeValue(bar, kAXValueAttribute as CFString, (Double(i) / 300) as CFNumber)
        _ = get(bar, kAXValueAttribute)
        times.append((ContinuousClock.now - t) / .milliseconds(1))
        usleep(4_000)
    }
    times.sort()
    print("half under \(times[150]) ms, 99 of 100 under \(times[297]) ms, slowest \(times[300]) ms")
default: print("tree, names, open, button, press, copy, keys, undo, follow or scroll")
}
