import SwiftUI

/// The line below everything that tells of a newer version. It is there only when there is something to tell.
struct UpdateBar: View {
    let updates: Updates
    @Environment(\.openURL) private var openURL
    @State private var hasCopied = false
    static let command = "brew upgrade --cask skill-studio"
    private static let page = URL(string: "https://github.com/sergical/skill-studio/releases/latest")!

    var body: some View {
        if let words {
            VStack(spacing: 0) {
                Divider()
                HStack(spacing: 10) {
                    if isTurning { ProgressView().controlSize(.small) }
                    Text(words).lineLimit(3).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                    if case .loading(_, let part) = updates.stage { ProgressView(value: part).frame(width: 140).labelsHidden() }
                    Spacer(minLength: 8)
                    buttons
                }
                .font(.callout)
                .padding(.horizontal, 14)
                .padding(.vertical, 8)
            }
            .background(Color("Page"))
            .accessibilityElement(children: .contain)
            .accessibilityLabel("Update")
            .onChange(of: words, initial: true) { AccessibilityNotification.Announcement(words).post() }
        }
    }

    private var isTurning: Bool {
        switch updates.stage {
        case .looking, .installing: true
        default: false
        }
    }

    private var words: String? {
        switch updates.stage {
        case .quiet: nil
        case .looking: "Looking for a newer version…"
        case .nothing(let words): words
        case .found(let offer, let cameBetween):
            switch updates.copy.place {
            case .homebrew: "\(news(offer, cameBetween)) Homebrew installed this app and also updates it. Quit Skill Studio, then in a terminal: \(Self.command)"
            case .locked(let folder): "\(news(offer, cameBetween)) Only an administrator can change the folder \(folder), so macOS will ask for a password."
            default: news(offer, cameBetween)
            }
        case .loading(let offer, _): "Loading Skill Studio \(offer.version)…"
        case .installing(let offer): "Checking Skill Studio \(offer.version). Then this window closes, and opens again as the new version."
        case .failed(let why): why
        case .notInstalled: "Skill Studio is not installed yet. Drag it into the folder Applications and open it from there, so that it can update itself."
        }
    }

    private func news(_ offer: Updates.Offer, _ cameBetween: Bool) -> String {
        "\(cameBetween ? "A newer version came in between, so nothing was installed yet. " : "")Skill Studio \(offer.version) is here."
    }

    @ViewBuilder private var buttons: some View {
        switch updates.stage {
        case .looking, .loading: Button("Cancel") { updates.cancel() }
        case .found(let offer, _):
            if updates.copy.place == .homebrew {
                Button(hasCopied ? "Copied" : "Copy Command") {
                    NSPasteboard.general.clearContents()
                    hasCopied = NSPasteboard.general.setString(Self.command, forType: .string)
                }
            } else {
                Button("Update and Restart") { updates.update(offer) }.id(offer).buttonStyle(.borderedProminent)
            }
            close
        case .failed:
            Button("Open Download Page") { openURL(Self.page) }
            Button("Try Again") { updates.look() }
            close
        case .nothing, .notInstalled: close
        case .quiet, .installing: EmptyView()
        }
    }

    private var close: some View {
        Button("Close", systemImage: "xmark") { updates.close() }.labelStyle(.iconOnly).buttonStyle(.plain).foregroundStyle(.secondary).help("Close")
    }
}
