// Drives the open window through the Mac's accessibility interface, the one VoiceOver uses. It moves no pointer.
//   ax PID tree                     every control: role, name, value, state
//   ax PID press "Codex" "Off"      presses one part of a switch, and prints the switch before and after
//   ax PID copy FROM TO             selects the text from one phrase to another, presses Cmd+C, prints what
//                                   the clipboard got, and puts the old clipboard back
//   ax PID keys                     arrows, Cmd+F, Escape, Cmd+1/2/3, and what each did
//   ax PID undo                     Cmd+Z after a press on Codex, and Cmd+Z while words are typed into the filter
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
let window = (get(app, kAXWindowsAttribute) as! [AXUIElement])[0]
func group(_ who: String) -> AXUIElement { find(window) { text($0, kAXRoleAttribute) == "AXRadioGroup" && name($0) == who }! }
func line(_ g: AXUIElement) -> String {
    name(g) + ": " + kids(g).map { "\(name($0))=\(text($0, kAXValueAttribute))\((get($0, kAXEnabledAttribute) as? Bool) == false ? " (closed)" : "")" }.joined(separator: ", ")
}

switch args[2] {
case "tree":
    all(window) { e, depth in
        let words = [name(e), text(e, kAXValueAttribute)].map { String($0.prefix(110)).replacingOccurrences(of: "\n", with: "⏎") }
        let flags = [("selected", kAXSelectedAttribute), ("focused", kAXFocusedAttribute)].filter { get(e, $0.1) as? Bool == true }.map(\.0)
        let role = text(e, kAXRoleAttribute)
        if words == ["", ""], flags.isEmpty, !["AXOutline", "AXTextField", "AXTextArea"].contains(role) { return }
        let count = role == "AXOutline" ? "\(kids(e).count { text($0, kAXRoleAttribute) == "AXRow" }) rows" : ""
        print(String(repeating: " ", count: depth) + role, words[0].debugDescription, words[1].debugDescription, count, flags.joined(separator: " "))
    }
case "press":
    print("before  " + line(group(args[3])))
    let part = kids(group(args[3])).first { name($0) == args[4] }!
    let done = AXUIElementPerformAction(part, kAXPressAction as CFString)
    usleep(300_000)
    print("after   " + line(group(args[3])) + "   (press: \(done == .success ? "accepted" : "error \(done.rawValue)"))")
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
    key(20, .maskCommand); print("  Cmd+3:", line(group("All agents")))
    key(19, .maskCommand); print("  Cmd+2:", line(group("All agents")))
    key(18, .maskCommand); print("  Cmd+1:", line(group("All agents")))
    key(53); say("Escape")
    key(125); say("down in the filter")
    key(53); say("Escape again")
    key(125); say("down")
    back()
case "undo":
    front()
    func filter() -> String { text(find(window) { text($0, kAXRoleAttribute) == "AXTextField" }!, kAXValueAttribute) }
    AXUIElementPerformAction(kids(group("Codex")).first { name($0) == "Off" }!, kAXPressAction as CFString)
    usleep(300_000)
    print("Off pressed       ", line(group("Codex")))
    key(3, .maskCommand)
    for k: CGKeyCode in [35, 2, 3] { key(k) }
    print("typed             ", filter().debugDescription)
    key(6, .maskCommand); usleep(300_000)
    print("Cmd+Z in the field", filter().debugDescription, line(group("Codex")))
    key(6, [.maskCommand, .maskShift]); usleep(300_000)
    print("Shift+Cmd+Z       ", filter().debugDescription)
    key(53); key(53)
    key(6, .maskCommand); usleep(300_000)
    print("Cmd+Z in the list ", line(group("Codex")))
    back()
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
default: print("tree, press, copy, keys, undo or scroll")
}
