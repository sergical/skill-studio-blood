import SwiftUI

/// The last 30 days as a calendar, what is looked at, and whose history is not known.
struct ActivityColumn: View {
    let browser: Browser

    private var activity: Activity { browser.activity }

    var body: some View {
        @Bindable var activity = activity
        VStack(spacing: 0) {
            BelowTitle()
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    VStack(spacing: 8) {
                        Picker("Agent", selection: $activity.lens.agent) {
                            Text("All agents").tag(Agent.ID?.none)
                            Divider()
                            ForEach(activity.heard) { Text($0.name).tag(Agent.ID?.some($0.id)) }
                        }
                        Picker("Start", selection: $activity.lens.kind) {
                            Text("However it started").tag(Uses.Kind?.none)
                            Divider()
                            ForEach(Uses.Kind.allCases, id: \.self) { Text($0.title).tag(Uses.Kind?.some($0)) }
                        }
                    }
                    .labelsHidden()
                    if let trouble = activity.trouble {
                        TroubleBar(words: "\(trouble.words)\(activity.counted.map { " These are the numbers from \($0.formatted(date: .omitted, time: .shortened))." } ?? "")", browser: browser) {
                            await browser.start()
                        }
                    }
                    if activity.told != nil {
                        CalendarGrid(activity: activity)
                        Text(status).font(.caption).foregroundStyle(.secondary)
                        if !activity.unheard.isEmpty || activity.told?.unread.isEmpty == false { gaps }
                    }
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
            }
        }
        .background(Color("Page"))
        .navigationTitle("Activity")
        .navigationSubtitle(activity.told == nil ? "" : "Last 30 days")
    }

    private var status: String {
        if activity.isCounting { return "Counting what is new…" }
        return activity.counted.map { "Counted at \($0.formatted(date: .omitted, time: .shortened))" } ?? " "
    }

    /// A zero must not be read as "not used" when nobody looked.
    private var gaps: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Not known").font(.headline).accessibilityAddTraits(.isHeader)
            ForEach(activity.unheard) { agent in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    AgentLogo(agent: agent.id).foregroundStyle(.secondary).frame(width: 16).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(agent.name)
                        Text("\(agent.since == nil ? "None of its uses" : "Some of its uses"): \(agent.why ?? "")").font(.callout).foregroundStyle(.secondary)
                    }
                }
                .accessibilityElement(children: .combine)
            }
            ForEach(activity.told?.unread ?? [], id: \.self) { one in
                Text("\(one.place): \(one.why)").font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
            }
        }
        .fixedSize(horizontal: false, vertical: true)
    }
}

extension Uses.Kind {
    var title: String {
        switch self {
        case .typed: "Typed by you"
        case .called: "Called by the agent"
        case .read: "Read as a file"
        }
    }
}

/// One cell for each day, in weeks. It takes the keyboard as a whole, and the arrow keys walk through it.
private struct CalendarGrid: View {
    let activity: Activity
    @FocusState private var isFocused: Bool

    var body: some View {
        let days = activity.month.days
        let most = days.map(\.found).max() ?? 0
        let calendar = Month.calendar
        let lead = days.first.flatMap { Month.date($0.id) }.map { (calendar.component(.weekday, from: $0) - calendar.firstWeekday + 7) % 7 } ?? 0
        Grid(horizontalSpacing: 3, verticalSpacing: 3) {
            GridRow {
                ForEach(0..<7, id: \.self) { at in
                    Text(Calendar.current.veryShortStandaloneWeekdaySymbols[(at + calendar.firstWeekday - 1) % 7]).font(.caption).foregroundStyle(.secondary)
                }
            }
            .accessibilityHidden(true)
            ForEach(0..<(lead + days.count + 6) / 7, id: \.self) { week in
                GridRow {
                    ForEach(0..<7, id: \.self) { at in
                        let index = week * 7 + at - lead
                        if days.indices.contains(index) {
                            let day = days[index]
                            DayCell(
                                day: day, share: most == 0 ? 0 : Double(day.found) / Double(most), isFirst: index == 0, isToday: day.id == activity.month.today,
                                isChosen: day.id == activity.day, isFocused: isFocused
                            ) {
                                activity.day = day.id == activity.day ? nil : day.id
                                isFocused = true
                            }
                        } else {
                            Color.clear.accessibilityHidden(true)
                        }
                    }
                }
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Uses by day")
        // As a field, so that a click and Tab reach it on every Mac.
        .focusable(interactions: .edit)
        .focused($isFocused)
        .focusEffectDisabled()
        .onKeyPress(.leftArrow) { step(-1) }
        .onKeyPress(.rightArrow) { step(1) }
        .onKeyPress(.upArrow) { step(-7) }
        .onKeyPress(.downArrow) { step(7) }
        .onKeyPress(.escape) {
            activity.day = nil
            return .handled
        }
    }

    private func step(_ by: Int) -> KeyPress.Result {
        activity.step(by)
        // The keyboard stays on the calendar as a whole, so VoiceOver would not say where it went.
        if let day = activity.chosen { AccessibilityNotification.Announcement("\(day.title), \(day.spoken)").post() }
        return .handled
    }
}

private struct DayCell: View {
    let day: Month.Day
    /// Of the busiest day.
    let share: Double
    let isFirst: Bool
    let isToday: Bool
    let isChosen: Bool
    let isFocused: Bool
    let choose: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(number).font(.system(size: 9)).fontWeight(isToday ? .bold : .regular).foregroundStyle(.secondary)
            Text(day.words ?? "–").font(.callout).monospacedDigit().foregroundStyle(day.found == 0 ? .tertiary : .primary)
                .frame(maxWidth: .infinity)
        }
        .lineLimit(1)
        .minimumScaleFactor(0.7)
        .padding(.horizontal, 4)
        .padding(.vertical, 3)
        .frame(height: 38)
        .background(day.found == 0 ? AnyShapeStyle(.quaternary.opacity(0.4)) : AnyShapeStyle(Color.accentColor.opacity(0.1 + 0.3 * share)), in: .rect(cornerRadius: 6))
        .overlay {
            if isChosen { RoundedRectangle(cornerRadius: 6).strokeBorder(isFocused ? Color.accentColor : .primary.opacity(0.6), lineWidth: 2) }
        }
        .contentShape(.rect)
        .onTapGesture(perform: choose)
        .accessibilityElement()
        .accessibilityLabel("\(day.title)\(isToday ? ", today" : "")")
        .accessibilityValue(day.spoken)
        .accessibilityAddTraits(isChosen ? [.isButton, .isSelected] : .isButton)
        .accessibilityAction(.default, choose)
    }

    /// With its month where one begins.
    private var number: String {
        let number = Int(day.id.suffix(2)) ?? 0
        guard isFirst || number == 1, let date = Month.date(day.id) else { return number.formatted() }
        return date.formatted(Date.FormatStyle(timeZone: .gmt).month(.abbreviated).day())
    }
}

extension Month.Day {
    /// As the person writes a day, with its weekday.
    var title: String { Month.date(id)?.formatted(Date.FormatStyle(timeZone: .gmt).weekday(.wide).month(.wide).day()) ?? id }

    var spoken: String { words == nil ? "Not known" : isWhole ? Month.uses(found) : "At least \(Month.uses(found))" }
}

extension Month {
    static func uses(_ found: Int) -> String { found == 0 ? "No use" : "\(found.formatted()) \(found == 1 ? "use" : "uses")" }
}
