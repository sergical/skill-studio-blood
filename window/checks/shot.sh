#!/bin/bash
# A picture of the open window, also when another window covers it: shot.sh PID OUT.png
set -eu
id=$(swift - "$1" <<'S'
import CoreGraphics
let pid = Int(CommandLine.arguments[1])!
let all = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
// The largest one: macOS adds small empty ones of its own, for text fields.
func size(_ w: [String: Any]) -> Double { let b = w["kCGWindowBounds"] as! [String: Double]; return b["Height"]! * b["Width"]! }
let own = all.filter { $0["kCGWindowOwnerPID"] as? Int == pid && $0["kCGWindowLayer"] as? Int == 0 }
print(own.max { size($0) < size($1) }!["kCGWindowNumber"]!)
S
)
screencapture -x -o -l "$id" "$2"
