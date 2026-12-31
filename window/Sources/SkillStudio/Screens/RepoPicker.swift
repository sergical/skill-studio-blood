import SwiftUI

struct RepoPicker: View {
    let browser: Browser

    var body: some View {
        let path = browser.library.repo
        let label = path.map(browser.library.label) ?? "Home folder"
        Menu {
            RepoMenu(browser: browser)
        } label: {
            Label(label, systemImage: path == nil ? "house" : "folder")
                .labelStyle(.titleAndIcon).lineLimit(1).truncationMode(.head)
        }
        .frame(maxWidth: 220)
        .help("Choose a repo · \(label)")
        .disabled(!browser.canNavigate)
    }
}

struct RepoMenu: View {
    let browser: Browser

    var body: some View {
        let navigation = browser.navigation
        Picker("Repo", selection: Binding { browser.library.repo } set: { path in Task { await browser.pick(path) } }) {
            Text("Home folder").tag(String?.none)
            ForEach(navigation.repos?.repos ?? []) { row in
                Text(row.folder).tag(Optional(row.repo))
            }
            if let repo = navigation.startingRepo, repo != browser.library.repo, let repos = navigation.repos,
               navigation.offers(repo), !repos.repos.contains(where: { $0.repo == repo }) {
                Text(browser.library.label(repo)).tag(Optional(repo))
            }
            if let repo = browser.library.repo, navigation.offers(repo), navigation.repos?.repos.contains(where: { $0.repo == repo }) != true {
                Text(browser.library.label(repo)).tag(Optional(repo))
            }
        }
        .pickerStyle(.inline)
        .labelsHidden()
        Divider()
        Button("Manage Repos…") { navigation.managing = true }
    }
}

/// These choices take effect immediately, separately from the draft of agent settings.
struct RepoSettings: View {
    let browser: Browser
    @Environment(\.dismiss) private var dismiss
    @State private var choosing = false
    @State private var saving = false
    @State private var problem: String?

    var body: some View {
        let navigation = browser.navigation
        VStack(alignment: .leading, spacing: 16) {
            Text("Repos").font(.title).fontWeight(.semibold).accessibilityAddTraits(.isHeader)
            Text("Include folders with skills of their own. Excluding a repo hides it even after new sessions there. These choices are personal and leave the repo’s files alone.")
                .foregroundStyle(.secondary)
            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    if let repos = navigation.repos {
                        if repos.repos.isEmpty { Text("No repos with skills to show.").foregroundStyle(.secondary) }
                        ForEach(repos.repos) { row in
                            let count = row.skills == 1 ? "1 skill" : "\(row.skills) skills"
                            folder(row.repo, detail: count + (row.added ? " · Added by you" : " · From history"))
                        }
                        ForEach(repos.empty, id: \.self) { path in folder(path, detail: "Missing or no skills") }
                        if !repos.hidden.isEmpty {
                            Text("Excluded").font(.headline).padding(.top, 8)
                            ForEach(repos.hidden, id: \.self) { path in folder(path, include: true) }
                        }
                        ForEach(repos.unread, id: \.self) { item in
                            Text("\(item.place) · \(item.why)").foregroundStyle(.secondary).textSelection(.enabled)
                        }
                    } else if navigation.problem == nil { ProgressView("Looking for repos…") }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            if let words = problem ?? navigation.problem {
                Text(words).textSelection(.enabled)
                if navigation.problem != nil { Button("Try Again") { Task { await browser.readRepos() } } }
            }
            HStack {
                Button("Add Folder…") { choosing = true }.disabled(!browser.library.canChange)
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(28)
        .frame(width: 520, height: 520)
        .disabled(saving)
        .interactiveDismissDisabled(saving)
        .task { await browser.readRepos() }
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.folder]) { result in
            do { save(try result.get().path, include: true) } catch { problem = error.localizedDescription }
        }
    }

    private func folder(_ path: String, detail: String? = nil, include: Bool = false) -> some View {
        let title = browser.library.label(path)
        let action = include ? "Include" : "Exclude"
        return HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text(title).lineLimit(2).truncationMode(.middle).help(path)
                if let detail { Text(detail).font(.callout).foregroundStyle(.secondary) }
            }
            Spacer()
            Button(action) { save(path, include: include) }
                .accessibilityLabel("\(action) \(title)")
                .disabled(!browser.library.canChange)
        }
        .padding(12)
        .card()
    }

    private func save(_ path: String, include: Bool) {
        saving = true
        Task {
            defer { saving = false }
            do throws(Trouble) {
                try await browser.library.include(path, include)
                problem = nil
                await browser.readRepos()
            } catch { problem = error.words }
        }
    }
}

struct ReviewSwitch: View {
    let change: Library.Review
    let library: Library
    @State private var preview: Reply<Change?>?
    @State private var problem: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(change.here ? "Change only in this repo?" : "Change the default?").font(.title2).bold()
            Text(library.label(change.repo)).foregroundStyle(.secondary)
            Text(change.here
                 ? "Personal settings apply only to you. Changes to files tracked by Git can affect everyone who shares this repo."
                 : "This choice can affect other folders. Changes to files tracked by Git can affect everyone who shares this repo.")
            ScrollView {
                if let text = preview?.said ?? problem {
                    Text(text).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                } else { ProgressView("Checking files…") }
            }
            HStack {
                Spacer()
                Button("Cancel") { library.review = nil }.keyboardShortcut(.cancelAction)
                Button("Apply") { library.confirm(change, allowing: preview?.isShared == true) }.disabled(preview == nil).buttonStyle(.borderedProminent)
            }
        }
        .padding(24)
        .frame(width: 520, height: 400)
        .task {
            do throws(Trouble) { preview = try await library.preview(change) } catch { problem = error.words }
        }
    }
}
