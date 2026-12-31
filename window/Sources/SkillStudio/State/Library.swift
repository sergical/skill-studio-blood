import Foundation
import Observation

/// The skills exactly as the program last told them, and the changes that wait for it.
///
/// Nothing here guesses. A switch shows its new state only when the program has said so, and no state at all while
/// nobody knows it. Changes run one at a time, in the order of the presses.
@Observable
final class Library {
    /// Where something is pressed, and where what came of it is said.
    enum Place: Hashable {
        /// One switch: a skill, and one agent or all of them.
        case one(Skill.ID, Agent.ID?)
        /// The switch and the buttons for several skills at once.
        case many([Skill.ID])
        /// The buttons on the page of a skill.
        case page(Skill.ID)
        /// The buttons on the page of a source.
        case source(Source.ID)
        /// A row of the history.
        case change(Past.ID)
        /// A command that the program offered, on the page of this agent, or else on Home.
        case offer([String], Agent.ID?)

        init(skill: Skill.ID, agent: Agent.ID? = nil) { self = .one(skill, agent) }

        /// Whether a press on either does the same: Home and the page of an agent can have one command.
        func isSame(as other: Place) -> Bool {
            if case .offer(let args, _) = self, case .offer(let others, _) = other { args == others } else { self == other }
        }
    }

    /// What can be said about a switch now.
    enum Shown: Equatable {
        /// What the program told. Nothing when the agents differ, or when this one does not load the skill.
        case told(Want?)
        /// The program broke since it told, or could not read the skill's folder.
        case unknown

        var want: Want? { if case .told(let want) = self { want } else { nil } }
    }

    /// What the program said about a press that did not do all it should.
    struct Complaint: Equatable {
        var said: String
        /// What was not done, when the rest was.
        var left: [Change.Left] = []
        /// The change that made the other part.
        var undo: Done?
    }

    /// A change that was made or taken back in this window, the place it was pressed at, and what it did in a few words.
    struct Done: Equatable {
        var id: String
        var place: Place
        var words: String
        /// Whether it is about agents or repos. Then only a new list tells what came of it.
        var needsList = false
        /// Undo and Redo belong to the same folder, even if the person has gone elsewhere.
        var repo: String?
    }

    /// How many changes of this window, and how many looks, have ended. What was asked for at another moment may be out of date.
    struct Moment: Hashable { var changes = 0, looks = 0 }

    /// How far a press is that has no answer yet.
    enum Progress { case working, waiting }

    /// What a press did, where its place does not show it.
    struct Note {
        var place: Place
        /// "Taken back" or "Made again", if either.
        var did: String?
        /// The change, where that is not clear from the place.
        var what: String?

        var words: String { words() }
        func words(for skill: String = "") -> String { [did.map { $0 + skill }, what].compactMap(\.self).joined(separator: ": ") }
    }

    fileprivate struct Press {
        enum What {
            case set([String], Want)
            /// Without a change it is the one that is the newest when its turn comes.
            case undo(Done?)
            /// Without a change it is the one that was taken back last when its turn comes.
            case redo(Done?)
            /// What the history offers for this change.
            case take(Past.Way, Done)
            /// Another command that the program offered, what it does in a few words, and the skills it names, when those words are only true of the ones it changes.
            case offered([String], String, [String] = [])
        }

        var what: What
        /// The switch that shows how it goes.
        var place: Place
        /// Whether the person allowed a change of settings that other people get from Git, for this press alone.
        var isAllowed = false
        /// The text of a new skill, for a command that reads one.
        var text: String?
        /// Hears where an undo or a redo worked, once it has its answer.
        var ended: (Place) -> Void = { _ in }

        /// Whether it makes a change of its own, and neither takes one back nor makes it again.
        var isNew: Bool {
            switch what {
            case .set, .offered: true
            case .undo, .redo, .take: false
            }
        }
    }

    private(set) var agents: [Agent] = []
    struct Access: Equatable { var agents, history: [Agent.ID] }
    var access: Access? { hasList ? Access(agents: agents.map(\.id), history: historyAgents) : nil }
    private(set) var historyAgents: [Agent.ID] = []
    /// Every agent there is, once the history named one that `agents` has not: a hidden one.
    private var others: [Agent] = []
    private(set) var skills: [Skill] = []
    private(set) var unread: [SkillList.Unread] = [] { didSet { doubted = Set(unread.flatMap(\.agents)) } }
    /// What the last count of uses knew of each agent, by the newest list.
    private(set) var heard: [Uses.Heard] = []
    /// The agents that may load more than the program could tell.
    private(set) var doubted: Set<Agent.ID> = []
    /// When `skills` was read, or nothing before the first answer. Goes up with every look, so what need not know that asks `hasList`.
    private(set) var read: Date?
    private(set) var hasList = false
    /// Why the newest look failed. `skills` is then still the list from before.
    private(set) var trouble: Trouble?
    /// Whether the person's shell did not tell where agents keep their folders. The list is then that of the usual places, and
    /// nothing can be changed.
    private(set) var isShellSilent = false
    /// What the program said when it could give only a part of the newest list.
    private(set) var remark: String?
    /// One for each switch, until it is pressed again.
    private(set) var complaints: [Place: Complaint] = [:]
    /// What the last press took back or made again, until the next one.
    private(set) var note: Note?
    /// What is said about an undo or a redo whose place the person did not see when it ended. A finished sentence, until the next press.
    var unseen: (place: Place, words: String)?
    /// The changes made in this window and not taken back, the newest last. None after the program broke in a change,
    /// because nobody knows then which one is the newest.
    private var made: [Done] = []
    /// Those that were taken back, the last one last, until another change is made.
    private var undone: [Done] = []
    private var unsure: Set<Skill.ID> = []
    /// Whether the whole list is only one from before. A page then tells about its own skill, and of no number.
    private(set) var knowsNothing = false
    /// The look that is under way.
    private var looking: Task<Void, Never>?
    /// The question to the shell that has no answer yet.
    private var asking: Task<Void, Never>?
    /// Tells of changes on the disk, once the window is open.
    private(set) var watch: Watch?
    /// Whether it does. Each look tries again.
    private(set) var isFollowing = true
    /// Whether a look was called for that has to wait for the changes of this window.
    private var isDue = false
    /// Whether the change that runs needs the look itself.
    private var isSettling = false
    /// The look that follows one that failed. Only one does, until a look succeeds.
    private var retry: Task<Void, Never>?
    private let retryAfter: Duration
    /// The skill whose page called for the last look, so that one which stays wrong does not call for ever.
    private var missed: Skill.ID?

    private var program: Program
    /// The person's own shell, until it has told its environment. Nothing when nobody needs to ask.
    private var shell: String?
    private let shellPatience: Duration
    /// The first one is with the program now.
    private var presses: [Press] = []
    /// Goes up with every change that ended. A look that began before it is out of date.
    private(set) var changes = 0
    /// Goes up with every look that ended, also a failed one, and when nothing is known any more. A page that was asked for before is out of date.
    private var looks = 0
    /// Goes up with every call for a look. One that came while a look was under way gets a look of its own after it.
    private var calls = 0

    var isLooking: Bool { looking != nil }
    var moment: Moment { Moment(changes: changes, looks: looks) }
    /// Whether a press still has no answer.
    var isBusy: Bool { !presses.isEmpty }
    var isAskingShell: Bool { asking != nil }
    /// Whether the list is that of the folders where a change would go.
    private var ready = false
    private(set) var moving = false
    private(set) var saving = false
    var repo: String? { program.repo }
    private(set) var repoRoot: String?

    /// The program's home may be different from the one Finder knows.
    func label(_ path: String) -> String {
        let prefix = program.folder + "/"
        return path.hasPrefix(prefix) ? "~/" + path.dropFirst(prefix.count) : path
    }

    var canChange: Bool { ready && !moving && !saving && review == nil && plan == nil }
    var canMove: Bool { !moving && !isBusy && !saving && review == nil && plan == nil }
    var canUndo: Bool { canChange && (!made.isEmpty || isBusy) }
    var canRedo: Bool { canChange && (presses.last.map { !$0.isNew } ?? !undone.isEmpty) }
    /// Where the change was made that Undo takes back now.
    var newest: Place? { made.last?.repo == repo ? made.last?.place : nil }
    /// The change itself.
    /// The change that was last taken back or made again, or was to be.
    private(set) var turned: Past.ID?
    /// What it did, in a few words.
    var newestWords: String? { made.last?.words }

    init(program: Program, shell: String? = nil, shellPatience: Duration = .seconds(15), retryAfter: Duration = .seconds(5)) {
        self.program = program
        self.shell = shell
        self.shellPatience = shellPatience
        self.retryAfter = retryAfter
    }

    func skill(_ id: Skill.ID) -> Skill? {
        skills.first { $0.id == id }
    }

    /// Whether the newest list has it. Else it is only shown as last seen.
    func isKnown(_ skill: Skill.ID) -> Bool { !unsure.contains(skill) }

    /// The one answer to "how does it stand?" for rows, filters, counts and switches.
    func shown(_ stand: any Stand, of skill: Skill.ID) -> Shown {
        unsure.contains(skill) ? .unknown : .told(stand.state)
    }

    /// Whether an agent sees this copy. Nothing when it may, in a place that could not be read.
    func loads(_ one: Skill.One) -> Bool? {
        one.loads ? true : one.refuses || !doubted.contains(one.agent) ? false : nil
    }

    func name(of agent: Agent.ID) -> String {
        (agents + others).first { $0.id == agent }?.name ?? agent
    }

    /// The other copies of a skill, in the order of the list.
    func twins(of skill: Skill) -> [Skill] {
        skills.filter { $0.name == skill.name && $0.id != skill.id }
    }

    /// One of these that has another copy under its name, in the same place, that is not among them. A command that goes by names would take that one too.
    func hasOther(_ skills: [Skill]) -> Skill? {
        skills.first { skill in twins(of: skill).contains { twin in twin.repo == skill.repo && !skills.contains { $0.id == twin.id } } }
    }

    /// One of these with another copy under its name in the same place, chosen or not. An export has room for one.
    func twinned(_ skills: [Skill]) -> Skill? { skills.first { skill in twins(of: skill).contains { $0.repo == skill.repo } } }

    /// The agent on whose page something is said that was pressed on the page of `agent`, or nothing for Home. Home stands in for an agent that is hidden since.
    func page(of agent: Agent.ID?) -> Agent.ID? { agents.contains { $0.id == agent } ? agent : nil }

    func progress(at place: Place) -> Progress? {
        if presses.first?.place.isSame(as: place) == true { return .working }
        return presses.contains { $0.place.isSame(as: place) } ? .waiting : nil
    }

    // MARK: Looking

    /// The first look, and another try when the shell was silent. Nothing is read before the shell has answered or its time
    /// is over: a list from the usual places would be a wrong one for a person who moved an agent's folder.
    /// From then on every change on the disk calls for a look.
    func open() async {
        // If detection already waited for the shell, Continue must go straight to the usual folders.
        if watch != nil || !isShellSilent { await prepare() }
        watch = watch ?? Watch { [weak self] _ in Task { await self?.look() } }
        await look()
    }

    /// Ask once before detection, without starting the watch or reading any skills or history.
    private func prepare() async {
        if let shell, asking == nil {
            asking = Task {
                let told = await program.inTerminal(of: shell, patience: shellPatience)
                (asking, isShellSilent) = (nil, told == nil)
                // What is shown until the new list is there may be from other folders.
                if let told {
                    (program, self.shell) = (told, nil)
                    forget()
                }
            }
        }
        await asking?.value
    }

    func settings() async throws(Trouble) -> AgentSettings {
        await prepare()
        guard !isShellSilent else { throw .refused("Your shell didn’t answer. Check your shell settings and try again.") }
        return try await program.inRepo(nil).settings()
    }

    func skipHistory() { program.historyMode = "off" }

    func repos() async throws(Trouble) -> Repos {
        await asking?.value
        return try await program.repos()
    }

    /// Repo preferences are personal and do not grant permission to read history.
    func include(_ path: String, _ include: Bool) async throws(Trouble) {
        guard canChange else { throw .refused("Wait for the list to load and try again.") }
        try await save(["repo", include ? "add" : "hide", path], words: include ? "Included a repo" : "Excluded a repo")
    }

    /// Only available before the first look or in the settings sheet, between changes.
    func saveSettings(_ arguments: [String]) async throws(Trouble) {
        try await save(arguments, words: "Changed agent settings")
        program.historyMode = "ask"
    }

    /// The agent's own command writes its settings, so it is no change that Undo knows.
    func connect(_ agent: Agent.ID) async throws(Trouble) -> String {
        guard canMove else { throw .refused("Wait for the current change to finish and try again.") }
        saving = true
        defer { saving = false }
        return try await program.inRepo(nil).take(["agents", "connect", agent]).said
    }

    private func save(_ arguments: [String], words: String) async throws(Trouble) {
        guard canMove else { throw .refused("Wait for the current change to finish and try again.") }
        saving = true
        defer { saving = false }
        let reply = try await program.inRepo(nil).take(arguments)
        guard !reply.isPartial else { throw .refused(reply.said) }
        if let id = reply.undo {
            undone = []
            made.append(Done(id: id, place: .change(id), words: words, needsList: true))
        }
        changes += 1
    }

    /// The person says that no agent's folder was moved. Holds until the app is opened again.
    func useUsualFolders() {
        if isShellSilent, asking == nil { (shell, isShellSilent, ready) = (nil, false, hasList) }
    }

    /// Asks the program for the whole list, as it is after this call. When that fails, the old list stays. There is one look at
    /// a time and at most one after it, and while this window changes something it comes after that.
    func look() async {
        if hasToWait { return }
        calls += 1
        let look = looking ?? Task {
            repeat { await asking?.value } while await !lookOnce() && !hasToWait
            looking = nil
        }
        looking = look
        await look.value
    }

    /// Counts the uses of skills, in the folders the person's shell told of.
    func count() async throws(Trouble) -> Uses {
        await asking?.value
        if isShellSilent { throw .refused("Your shell did not answer, so it is not known where your agents keep their history.") }
        return try await program.uses()
    }

    /// What was changed, the newest first, in the folders the person's shell told of.
    func history(limit: Int) async throws(Trouble) -> [Past] {
        await asking?.value
        let changes = try await program.history(limit: limit)
        await learnNames(in: changes)
        return changes
    }

    /// What needs the person, in the folders the person's shell told of.
    func problems() async throws(Trouble) -> [Problem] {
        await asking?.value
        return try await program.problems()
    }

    func compare(_ skill: Skill.ID) async throws(Trouble) -> String {
        await asking?.value
        return try await program.compare(skill)
    }

    func withProblem() async throws(Trouble) -> Set<Skill.ID> {
        await asking?.value
        return try await program.withProblem()
    }

    func advice() async throws(Trouble) -> Reply<Advised> {
        await asking?.value
        return try await program.advice()
    }

    func limit(of agent: Agent.ID) async throws(Trouble) -> Reply<Limit> {
        await asking?.value
        return try await program.limit(of: agent)
    }

    private func learnNames(in changes: [Past]) async {
        if others.isEmpty, !Set(changes.flatMap(\.named)).isSubset(of: agents.map(\.id)) { others = (try? await program.agents()) ?? [] }
    }

    /// Whether this window changes something. Then the look comes after it.
    private var hasToWait: Bool {
        if isBusy, !isSettling { isDue = true }
        return isBusy && !isSettling
    }

    /// Keep the previous list and watch until Blood can read the new folder. While a press is
    /// queued the folder cannot change, and while we move no new press can enter the queue.
    func visit(_ path: String?) async throws(Trouble) {
        guard canMove else { throw .refused("Wait for the current change to finish and try again.") }
        moving = true
        defer { moving = false }
        let since = Watch.now
        let destination = program.inRepo(path)
        let reply = try await destination.list()
        program = destination
        // Even an unread folder must never carry rows over from a different repo.
        (skills, missed, note, unseen, complaints) = ([], nil, nil, nil, [:])
        looks += 1
        show(reply, since: since)
    }

    private func show(_ reply: Reply<SkillList>, since: UInt64) {
        take(reply.content)
        if let watch { isFollowing = watch.follow(reply.content.watch, since: since) }
        (read, hasList, trouble, remark) = (.now, true, nil, reply.isPartial ? reply.said : nil)
        retry?.cancel()
        retry = nil
        if shell == nil { ready = true }
    }

    /// Whether nothing happened meanwhile that calls for another look.
    private func lookOnce() async -> Bool {
        let (call, change, isTold, since, folder) = (calls, changes, shell == nil, Watch.now, repo)
        defer { looks += 1 }
        do {
            let reply = try await program.list()
            guard folder == repo else { return false }
            guard change == changes, isTold == (shell == nil) else { return false }
            show(reply, since: since)
        } catch {
            guard folder == repo else { return false }
            trouble = error
            if error.isBroken { forget() }
            if watch != nil, retry == nil {
                retry = Task {
                    try? await Task.sleep(for: retryAfter)
                    if !Task.isCancelled { await look() }
                }
            }
        }
        return call == calls && change == changes
    }

    /// Asks for the page of a skill, and brings its row up to date with it.
    func page(of skill: Skill.ID) async throws(Trouble) -> Page {
        let (change, look) = (changes, looks)
        do throws(Trouble) {
            let told = try await program.show(skill)
            guard let page = told.pages.first(where: { $0.id == skill }) else { throw .unreadable }
            await learnNames(in: page.changes ?? [])
            // A change or a look that ended meanwhile may know better.
            guard change == changes, look == looks else { return page }
            let new = told.unread.filter { !unread.contains($0) }
            if !new.isEmpty { unread += new }
            if take(told.rows) { await lookOver(skill) } else { missed = nil }
            return page
        } catch {
            // It may be gone. Then only a new list says so.
            if case .refused = error { await lookOver(skill) }
            throw error
        }
    }

    private func lookOver(_ skill: Skill.ID) async {
        guard missed != skill else { return }
        missed = skill
        await look()
    }

    /// From now on nothing is known until the next list, and no page that was asked for before counts.
    private func forget() {
        (unsure, knowsNothing) = (Set(skills.map(\.id)), true)
        looks += 1
    }

    /// A skill that is not in the list is gone, unless its folder could not be read. Then it stays where it was, and
    /// how it stands is not known.
    private func take(_ list: SkillList) {
        var rows = list.skills
        let told = Set(rows.map(\.id))
        let hidden = skills.filter { skill in !told.contains(skill.id) && list.unread.contains { $0.holds(skill) } }
        (unsure, knowsNothing) = (Set(hidden.map(\.id)), false)
        if !hidden.isEmpty {
            var next = 0
            for skill in skills {
                if let row = rows.firstIndex(where: { $0.id == skill.id }) {
                    next = row + 1
                } else if unsure.contains(skill.id) {
                    rows.insert(skill, at: next)
                    next += 1
                }
            }
        }
        // What is written with the same value is told to nobody, so nothing is drawn again for it.
        repoRoot = list.repo
        historyAgents = list.history
        (agents, skills, unread, heard) = (list.agents, rows, list.unread, list.counted?.agents ?? [])
    }

    // MARK: Changing

    /// Asks the program to set a switch, also when it seems to stand there already. One that has not started yet gives
    /// way to a newer one on the same switch.
    func press(_ want: Want, at place: Place, here: Bool = false) {
        guard canChange else { return }
        let args: [String]
        switch place {
        case .one(let skill, let agent): args = Program.setting([skill], to: want, for: agent, here: here)
        case .many(let skills): args = Program.setting(skills, to: want, for: nil, here: here)
        default: return
        }
        if let repo {
            review = Review(repo: repo, args: args, place: place, want: want, here: here)
            return
        }
        guard !here else { return }
        enqueue(args, want, place)
    }

    /// Turns the plugin that brings a skill on or off, with all it has.
    func turn(_ plugin: Page.Plugin, at place: Place) {
        guard canChange else { return }
        let want: Want = plugin.isOff ? .automatic : .off
        let args = Program.setting([plugin.name], to: want, for: nil, here: false)
        if let repo { review = Review(repo: repo, args: args, place: place, want: want, here: false) } else { enqueue(args, want, place) }
    }

    struct Review: Identifiable {
        let id = UUID()
        let repo: String
        let args: [String]
        let place: Place
        let want: Want
        let here: Bool
    }
    var review: Review?

    func preview(_ change: Review) async throws(Trouble) -> Reply<Change?> {
        try await program.inRepo(change.repo).preview(change.args)
    }

    /// `allowing` when the person has read in the preview that other people get these settings from Git.
    func confirm(_ change: Review, allowing: Bool) {
        guard review?.id == change.id, repo == change.repo else { return }
        review = nil
        enqueue(change.args, change.want, change.place, allowing: allowing)
    }

    /// How several skills stand together, for one switch: it takes what each of them takes.
    func together(_ skills: [Skill]) -> Skill.Together {
        let states = Set(skills.map(\.all.state))
        let can = Want.choices.filter { want in skills.allSatisfy { $0.all.can.contains(want) } }
        let closed = skills.first { $0.all.can.count < Want.choices.count && $0.all.why != nil }
        return Skill.Together(state: states.count == 1 ? states.first ?? nil : nil, why: can.count == Want.choices.count ? nil : closed.flatMap { skill in skill.all.why.map { "\(skill.name): \($0)" } }, can: can)
    }

    /// What can be done with the files of a skill.
    enum Act { case mend, update, original, own, remove }

    /// A command about skills that the person reads before it runs.
    struct Plan: Identifiable {
        let id = UUID()
        let act: Act
        /// Where it was pressed.
        let place: Place
        let names: [String]
        let repo: String?
        var args: [String]
        /// What a command is about, in the names that the person knows. A way out can be about fewer.
        func names(in args: [String], _ skill: (Skill.ID) -> Skill?) -> [String] {
            func about(_ args: [String]) -> [String] { Array(args.dropFirst().prefix { !$0.hasPrefix("--") }) }
            return about(args) == about(self.args) ? names : about(args).map { skill($0)?.name ?? $0 }
        }
        /// What the person knows it by.
        var name: String { names.count == 1 ? names[0] : "\(names.count) skills" }

        /// What can be read in the same way when there is nothing to confirm. A plugin can be read about here too, but its preview has nothing to confirm: Claude Code has no way back for it.
        func ways(after told: Weighed) -> [Past.Way] {
            told.confirm != nil ? [] : told.next.filter { ["fix", "update", "own", "remove"].contains($0.args.first) }
                .map { Past.Way(say: $0.say, args: $0.args.filter { $0 != "--preview" }) }
        }

        /// What the person has to do outside this app.
        func toDo(after told: Weighed) -> [String] { told.next.filter(\.args.isEmpty).map(\.say) }
    }
    var plan: Plan?

    /// For several skills they are all of this repo or all for every folder: one command is about one of the two.
    /// `all` are those that the person chose, when some of them have nothing to do for this command.
    func plan(_ act: Act, for skills: [Skill], of all: [Skill]? = nil, at place: Place) {
        guard canChange, let skill = skills.first else { return }
        // Those that go by names would change a copy that nobody chose.
        let isByID = act == .mend || (act == .remove && skills.count == 1)
        guard isByID || hasOther(all ?? skills) == nil else { return }
        let (here, names) = (skill.repo == nil ? [] : ["--here"], once(skills.map(\.name)))
        let args = switch act {
        case .mend: ["fix", skill.id]
        case .update: ["update"] + names + here
        case .original: ["update"] + names + ["--original"] + here
        case .own: ["own"] + names + here
        // With other copies it is about this one.
        case .remove: ["remove"] + (skills.count == 1 && !twins(of: skill).isEmpty ? [skill.id] : names) + here
        }
        plan = Plan(act: act, place: place, names: names, repo: repo, args: args)
    }

    /// The same for all that a source brought.
    func plan(_ act: Act, for source: Source) {
        guard canChange, source.isOurs else { return }
        plan = Plan(act: act, place: .source(source.id), names: [source.name], repo: repo, args: [act == .remove ? "remove" : "update", source.asked] + (source.repo == nil ? [] : ["--here"]))
    }

    func sources() async throws(Trouble) -> SourceList {
        await asking?.value
        return try await program.sources()
    }

    func newer() async throws(Trouble) -> Newer {
        await asking?.value
        return try await program.newer()
    }

    func export(_ skills: [Skill], to folder: URL) async throws(Trouble) -> String {
        await asking?.value
        return try await program.export(once(skills.map(\.name)), to: folder.path(percentEncoded: false), here: skills.first?.repo != nil)
    }

    /// Two copies have one name.
    private func once(_ names: [String]) -> [String] { names.enumerated().filter { names.firstIndex(of: $1) == $0 }.map(\.element) }

    /// What a source has. It is for every folder, wherever the window looks.
    func offer(_ source: String, _ names: [String]) async throws(Trouble) -> Offered {
        await asking?.value
        return try await program.inRepo(nil).offer(source, names)
    }

    func find(_ words: String) async throws(Trouble) -> Finds {
        await asking?.value
        return try await program.inRepo(nil).find(words)
    }

    /// Adds what the person has read, in the words the program gave for it.
    func add(_ args: [String], _ names: [String], text: String? = nil, ended: @escaping (Place) -> Void) {
        begin(Press(what: .offered(args, words(args, about: names), names), place: .offer(args, nil), text: text, ended: ended))
    }

    func weigh(_ plan: Plan) async throws(Trouble) -> Weighed {
        try await program.inRepo(plan.repo).weigh(plan.args)
    }

    /// Runs what the person has read, in the words the program gave for it. `allowing` when that named settings that other people get from Git.
    func confirm(_ plan: Plan, _ args: [String], allowing: Bool, ended: @escaping (Place) -> Void) {
        guard self.plan?.id == plan.id, repo == plan.repo else { return }
        self.plan = nil
        let names = plan.names(in: args, skill)
        begin(Press(what: .offered(args, words(args, about: names), names), place: plan.place, isAllowed: allowing && !args.contains("--allow-shared"), ended: ended))
    }

    /// What a command does, in a few words, when it is about these.
    private func words(_ args: [String], about names: [String]) -> String {
        Past.words(([args[0]] + names + args.dropFirst().drop { !$0.hasPrefix("--") }).joined(separator: " "), skills: names, name).whole
    }

    /// What the first press would do to settings that other people get from Git. It and those behind it wait for the person's answer,
    /// so the yes is for the very change that was asked about.
    struct Consent { let said: String }
    private(set) var consent: Consent?
    private var unasked: Consent?

    func allow() {
        guard consent != nil else { return }
        consent = nil
        presses[0].isAllowed = true
        Task { await work() }
    }

    func refuse() {
        guard consent != nil else { return }
        consent = nil
        let press = presses.removeFirst()
        press.ended(press.place)
        Task { await work() }
    }

    private func enqueue(_ args: [String], _ want: Want, _ place: Place, allowing: Bool = false) {
        // An undo takes back what was pressed before it, so that has to stay.
        let first = max(1, (presses.lastIndex { !$0.isNew } ?? 0) + 1)
        if first < presses.count { presses[first...].removeAll { $0.place == place } }
        begin(Press(what: .set(args, want), place: place, isAllowed: allowing))
    }

    /// Takes back this change, or else the newest one, with those that still wait. Which one that is, is known only when its
    /// turn comes.
    func undo(_ change: Done? = nil, ended: @escaping (Place) -> Void = { _ in }) {
        guard let place = change?.place ?? presses.last?.place ?? made.last?.place else { return }
        begin(Press(what: .undo(change), place: place, ended: ended))
    }

    /// Makes the change again that was taken back last.
    func redo(ended: @escaping (Place) -> Void = { _ in }) {
        guard canRedo, let place = presses.last?.place ?? undone.last?.place else { return }
        begin(Press(what: .redo(nil), place: place, ended: ended))
    }

    /// Does what the history offers for a change. A second press on the same one while the first has no answer is none.
    func take(_ way: Past.Way, of change: Past) {
        let place = Place.change(change.id)
        guard progress(at: place) == nil else { return }
        begin(Press(what: .take(way, Done(id: change.id, place: place, words: change.words(name).whole, needsList: change.isAboutList, repo: repo)), place: place))
    }

    /// Runs a command that the program offered for these skills, on the page of this agent or else on Home. Undo takes it back as any other.
    func take(_ way: Past.Way, about names: [String], on agent: Agent.ID?) {
        let place = Place.offer(way.args, agent)
        guard progress(at: place) == nil else { return }
        begin(Press(what: .offered(way.args, Past.words(way.args.joined(separator: " "), skills: names, name).whole), place: place))
    }

    /// For the end of the app: from now on nothing is started, also no press that waits. Answers whether nothing runs.
    func stop() -> Bool { program.runs.stop() }

    /// Returns when the change that runs has ended, and all else that was started.
    func stopped() async { await program.runs.stopped() }

    private func begin(_ press: Press) {
        guard canChange else { return }
        for place in complaints.keys where place.isSame(as: press.place) { complaints[place] = nil }
        (note, unseen) = (nil, nil)
        presses.append(press)
        if presses.count == 1 { Task { await work() } }
    }

    private func work() async {
        while let press = presses.first {
            let isUnclear = await run(press)
            changes += 1
            if isUnclear {
                isSettling = true
                await look()
                isSettling = false
                // The bar over the list says why. The states in it are from before the change.
                if trouble != nil { forget() }
            }
            // Only now, so that no answer comes while this is still at work.
            if let asked = unasked { (consent, unasked) = (asked, nil); return }
            let place = presses.removeFirst().place
            press.ended(place)
        }
        if isDue {
            isDue = false
            await look()
        }
    }

    /// Whether only a fresh list can tell what holds now.
    private func run(_ press: Press) async -> Bool {
        var place = press.place
        /// Goes to the switch of a change that was made before.
        func turn(to change: Done) {
            place = change.repo == repo ? change.place : .change(change.id)
            turned = change.id
            presses[0].place = place
        }
        /// There is no such change.
        func say(_ words: String) -> Bool {
            // After what the press before it said, which tells why.
            complaints[place] = Complaint(said: [complaints[place]?.said, words].compactMap(\.self).joined(separator: " "))
            return false
        }
        do {
            let reply: Reply<Change?>
            let words: String
            /// The change that is taken back or made again, and what the program is asked to do with it.
            var target: Done?
            var way: [String] = []
            let allowed = press.isAllowed ? ["--allow-shared"] : []
            /// Whether it says beside the place what it did, and how that is called.
            var did: String?
            var new: Note?
            switch press.what {
            case .set(let args, let want):
                words = want.title
                reply = try await program.take(args + allowed)
                // One that changed nothing leaves the way back open.
                if reply.undo != nil { undone = [] }
            case .offered(let args, let asked, let names):
                reply = try await program.take(args + allowed, text: press.text)
                // An update leaves out what the person edited.
                let changed = Set((reply.content?.skills ?? []).map(\.name) + (reply.content?.gone ?? []).compactMap { skill($0)?.name })
                let those = names.filter(changed.contains)
                let said = those.isEmpty || those.count == names.count ? asked : self.words(args, about: those)
                words = said
                if let id = reply.undo {
                    (undone, new) = ([], Note(place: place, what: said))
                    // The page it was pressed on goes with the skill.
                    let its: [Skill.ID] = switch place {
                    case .page(let skill): [skill]
                    case .many(let skills): skills
                    default: []
                    }
                    if reply.content?.gone.contains(where: its.contains) == true { unseen = (.change(id), said) }
                }
            case .undo(let named):
                guard let change = named ?? made.last else { return say("Nothing was taken back, because no change is known to have been made.") }
                turn(to: change)
                (target, way, words, did) = (change, ["undo", change.id], change.words, "Taken back")
                reply = try await program.inRepo(change.repo).take(way)
            case .take(let offered, let row):
                // Cmd+Z goes back to the switch it was made at, if that was in this window.
                let change = (made + undone).last { $0.id == row.id } ?? row
                (target, way, words) = (change, offered.args, change.words)
                reply = try await program.inRepo(change.repo).take(way + allowed)
            case .redo(let named):
                guard let change = named ?? undone.last else { return say("Nothing was made again, because no change is known to have been taken back.") }
                turn(to: change)
                presses[0].what = .redo(change)
                (target, way, words, did) = (change, ["redo", change.id], change.words, "Made again")
                reply = try await program.inRepo(change.repo).take(way + allowed)
            }
            // What was not changed has no part in taking it back.
            var its = place
            if case .many(let skills) = place {
                // A switch answers for all it was asked about, also for one that stood there already.
                let isSwitch = if case .set = press.what { true } else { false }
                let told = (reply.content?.skills ?? []).filter { row in !isSwitch || skill(row.id).map { $0.all != row.all || $0.each != row.each } != false }
                let changed = Set(told.map(\.id) + (reply.content?.gone ?? []))
                let those = skills.filter(changed.contains)
                if !those.isEmpty, those.count < skills.count { its = those.count == 1 ? .page(those[0]) : .many(those) }
            }
            let done = reply.undo.map { Done(id: $0, place: its, words: words, repo: repo) }
            // What the program names can be taken back, also when only a part was done. What it does not name is no longer in effect.
            if let target {
                undone.removeAll { $0.id == target.id }
                if done == nil { made.removeAll { $0.id == target.id } }
                if done == nil, way == ["undo", target.id] { undone.append(target) }
                // It may have been pressed in the history, after the switch had refused.
                complaints[target.place] = nil
            }
            if let done, !made.contains(where: { $0.id == done.id }) { made.append(target ?? done) }
            complaints[place] = reply.isPartial ? Complaint(said: reply.said, left: reply.content?.left ?? [], undo: done) : nil
            if let did { new = Note(place: place, did: did, what: done == nil || way.first == "redo" ? words : nil) }
            // What was pressed since may have changed it again.
            if presses.count == 1, let new { note = new }
            // A reply from undoing a change elsewhere describes that folder, never this list.
            if let target, target.repo != repo { return true }
            guard let change = reply.content else {
                // It is done, and only a new list tells what changed.
                forget()
                return true
            }
            return take(change.skills, gone: change.gone) || target?.needsList == true
        } catch {
            var undo: Done?
            if case .undo(let named) = press.what { undo = named }
            if case .shared(let said) = error { unasked = Consent(said: said) } else { complaints[place] = Complaint(said: error.words, undo: undo) }
            // A program that is not there wrote nothing.
            if error.isBroken, error != .missing {
                forget()
                (made, undone) = ([], [])
            }
            // Also when it did nothing: it may have settled an earlier change first.
            return true
        }
    }

    /// Whether a skill came, went or has another name now. Only a list tells where it belongs.
    private func take(_ rows: [Skill], gone: [Skill.ID] = []) -> Bool {
        let known = Dictionary(uniqueKeysWithValues: skills.map { ($0.id, $0.name) })
        for var skill in rows {
            // Only what is another one is written, because all that shows it is drawn again.
            if let row = skills.firstIndex(where: { $0.id == skill.id }) {
                skill.record = skills[row].record
                if skills[row] != skill { skills[row] = skill }
            } else {
                skills.append(skill)
            }
            if unsure.contains(skill.id) { unsure.remove(skill.id) }
        }
        skills.removeAll { gone.contains($0.id) }
        unsure.subtract(gone)
        return !gone.isEmpty || rows.contains { known[$0.id] != $0.name }
    }
}
