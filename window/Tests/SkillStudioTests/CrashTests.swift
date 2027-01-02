import Foundation
import Testing

@testable import SkillStudio

/// A real report of macOS, in which all that names a person, a Mac or a skill was changed to begin with SECRET.
@Test func `a crash report has where the program stopped, and no path, message or name of the person`() throws {
    let file = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "Reports/skill-studio.ips")
    let crash = try #require(Crash(Data(contentsOf: file), version: "0.6.0"))
    let fault = try #require(crash.event.exception.values.first)
    #expect(fault.type == "EXC_CRASH" && fault.value == "SIGSEGV")
    #expect(fault.stacktrace.frames.last?.function == "__pthread_kill" && fault.stacktrace.frames.contains { $0.in_app })
    let sent = try #require(String(data: JSONEncoder().encode(crash.event), encoding: .utf8))
    #expect(!sent.contains("SECRET") && !sent.contains("/"))
}

@Test func `a crash from before the person switched reports on is not sent, also if macOS wrote its report later`() throws {
    let folder = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "Reports")
    let crashed = try Date("2027-01-02T02:30:34Z", strategy: .iso8601)
    #expect(CrashReports.reports(in: folder, after: crashed - 60).count == 1)
    #expect(CrashReports.reports(in: folder, after: crashed + 60).isEmpty)
}
