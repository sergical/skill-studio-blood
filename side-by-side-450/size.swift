// size PID WIDTH HEIGHT: gives the app's window that size in points, and prints what it then has.
import AppKit
import ApplicationServices
let args = CommandLine.arguments
let app = AXUIElementCreateApplication(pid_t(args[1])!)
var v: CFTypeRef?
AXUIElementCopyAttributeValue(app, kAXWindowsAttribute as CFString, &v)
let window = (v as! [AXUIElement])[0]
var at = CGPoint(x: 120, y: 40), size = CGSize(width: Double(args[2])!, height: Double(args[3])!)
AXUIElementSetAttributeValue(window, kAXPositionAttribute as CFString, AXValueCreate(.cgPoint, &at)!)
AXUIElementSetAttributeValue(window, kAXSizeAttribute as CFString, AXValueCreate(.cgSize, &size)!)
usleep(300_000)
AXUIElementCopyAttributeValue(window, kAXSizeAttribute as CFString, &v)
AXValueGetValue(v as! AXValue, .cgSize, &size)
print(Int(size.width), Int(size.height))
