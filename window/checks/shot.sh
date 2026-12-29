#!/bin/bash
# A picture of the open window, also when another window covers it: shot.sh PID OUT.png
set -eu
id=$(swift - "$1" <<'S'
import CoreGraphics
let pid = Int(CommandLine.arguments[1])!
let all = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
for w in all where w["kCGWindowOwnerPID"] as? Int == pid && w["kCGWindowLayer"] as? Int == 0 {
    let b = w["kCGWindowBounds"] as! [String: Double]
    if b["Height"]! > 300 { print(w["kCGWindowNumber"]!); break }
}
S
)
screencapture -x -o -l "$id" "$2"
