import SwiftUI

/// The uses of the chosen day, or of all 30: by hour, by skill and by repo.
struct ActivityPage: View {
    let browser: Browser

    private static let first = 10

    private var activity: Activity { browser.activity }

    var body: some View {
        Group {
            if activity.told == nil { waiting } else { content }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color("Page"))
    }

    @ViewBuilder private var waiting: some View {
        if activity.trouble == nil {
            ProgressView("Reading what your agents wrote down. The first time can take minutes.").multilineTextAlignment(.center).padding()
        } else {
            ContentUnavailableView("Uses are not known yet", systemImage: "calendar", description: Text("They could not be counted."))
        }
    }

    private var content: some View {
        let (day, tally) = (activity.chosen, activity.tally)
        return ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(day?.title ?? "Last 30 days").font(.title).fontWeight(.semibold).accessibilityAddTraits(.isHeader)
                        Spacer()
                        if day != nil { Button("Show All 30 Days") { activity.day = nil } }
                    }
                    Text(summary(day, tally))
                    Text(explanation(day)).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                .padding(.bottom, 24)
                if tally.found > 0 {
                    if day != nil { HourStrip(hours: tally.hours).padding(.bottom, 28) }
                    heading("By skill")
                    ForEach(activity.showsAll ? tally.skills : Array(tally.skills.prefix(Self.first))) { row in
                        let copy = row.copy(in: browser.library.skills)
                        UseRow(name: row.id, help: copy == nil ? "No agent that used it loads a skill of this name here" : "Open this skill", found: row.found, most: tally.skills[0].found, open: copy.map { id in { browser.open(id) } })
                    }
                    if tally.skills.count > Self.first {
                        Button(activity.showsAll ? "Show the First \(Self.first)" : "Show All \(tally.skills.count.formatted()) Skills") { activity.showsAll.toggle() }.padding(.top, 6)
                    }
                    heading("By repo").padding(.top, 24)
                    ForEach(tally.places) { row in
                        UseRow(name: name(of: row.id, among: tally.places), help: (row.id as NSString).abbreviatingWithTildeInPath, found: row.found, most: tally.places[0].found, open: nil)
                    }
                }
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
    }

    private func heading(_ words: String) -> some View {
        Text(words).font(.headline).accessibilityAddTraits(.isHeader).padding(.bottom, 6)
    }

    private func summary(_ day: Month.Day?, _ tally: Month.Tally) -> String {
        if let day, day.words == nil { return "Not known" }
        let isWhole = day?.isWhole ?? activity.month.days.allSatisfy(\.isWhole)
        // Without a use there is nothing to be sure of while some of it is not known.
        if tally.found == 0 { return isWhole ? "No use of a skill found" : "Not known" }
        var words = isWhole ? Month.uses(tally.found) : "At least \(Month.uses(tally.found))"
        words += " of \(tally.skills.count.formatted()) \(tally.skills.count == 1 ? "skill" : "skills")"
        if let comparison = day.flatMap(activity.month.comparison) { words += ". \(comparison)" }
        return words + "."
    }

    /// What the numbers mean, where they stand.
    private func explanation(_ day: Month.Day?) -> String {
        if let agent = activity.lens.agent, let one = activity.unheard.first(where: { $0.id == agent }), let why = one.why { return "\(one.name): \(why)" }
        let use = "One use is one skill in one session on one day."
        guard let day, activity.month.comparison(of: day) != nil, let usual = activity.month.usual(beside: day.id) else { return use }
        return "\(use) A usual day has \(Month.uses(usual)): the middle one of the other days that had any, without today and days of which not all is known."
    }

    /// The last part of a path, with the one before when two would look alike.
    private func name(of place: String, among rows: [Month.Row]) -> String {
        if place.isEmpty { return "Not known" }
        func last(_ path: String, _ parts: Int) -> String { path.split(separator: "/").suffix(parts).joined(separator: "/") }
        return last(place, rows.count { last($0.id, 1) == last(place, 1) } > 1 ? 2 : 1)
    }
}

/// How many uses each hour of the day had.
private struct HourStrip: View {
    let hours: [Int]

    var body: some View {
        let most = max(hours.max() ?? 1, 1)
        VStack(alignment: .leading, spacing: 6) {
            Text("By hour").font(.headline).accessibilityAddTraits(.isHeader)
            HStack(alignment: .bottom, spacing: 3) {
                ForEach(0..<24, id: \.self) { hour in
                    VStack(spacing: 3) {
                        Text(hours[hour] == 0 ? " " : hours[hour].formatted()).font(.system(size: 9)).monospacedDigit().foregroundStyle(.secondary).fixedSize()
                        RoundedRectangle(cornerRadius: 2)
                            .fill(hours[hour] == 0 ? AnyShapeStyle(.quaternary) : AnyShapeStyle(Color.accentColor))
                            .frame(height: hours[hour] == 0 ? 2 : 4 + 52 * CGFloat(hours[hour]) / CGFloat(most))
                    }
                    .frame(maxWidth: .infinity)
                    .accessibilityElement()
                    .accessibilityLabel("\(words(hour)), \(Month.uses(hours[hour]))")
                    .accessibilityAddTraits(.isStaticText)
                    .accessibilityHidden(hours[hour] == 0)
                }
            }
            .frame(height: 74, alignment: .bottom)
            HStack(spacing: 0) {
                ForEach([0, 6, 12, 18], id: \.self) { Text(words($0)).frame(maxWidth: .infinity, alignment: .leading) }
            }
            .font(.caption).foregroundStyle(.secondary).accessibilityHidden(true)
            Text("Each session counts at its last use on that day.").font(.caption).foregroundStyle(.secondary)
        }
    }

    private func words(_ hour: Int) -> String {
        Date(timeIntervalSince1970: Double(hour) * 3600).formatted(Date.FormatStyle(timeZone: .gmt).hour())
    }
}

/// A name, its number, and a bar as long as its part of the largest one.
private struct UseRow: View {
    let name: String
    let help: String
    let found: Int
    let most: Int
    /// Nothing when there is nowhere to go.
    let open: (() -> Void)?

    var body: some View {
        HStack(spacing: 12) {
            Group {
                if let open { Button(name, action: open).buttonStyle(.link) } else { Text(name) }
            }
            .lineLimit(1)
            .frame(maxWidth: .infinity, alignment: .leading)
            Text(found.formatted()).monospacedDigit().foregroundStyle(.secondary)
            Capsule().fill(.quaternary).frame(width: 120, height: 5)
                .overlay(alignment: .leading) { Capsule().fill(Color.accentColor).frame(width: max(5, 120 * CGFloat(found) / CGFloat(most))) }
                .accessibilityHidden(true)
        }
        .frame(height: 26)
        .help(help)
        .accessibilityElement(children: open == nil ? .combine : .contain)
    }
}
