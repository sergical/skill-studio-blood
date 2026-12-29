import os

nonisolated enum Log {
    static let program = Logger(subsystem: "dev.skill-studio.window", category: "program")
}
