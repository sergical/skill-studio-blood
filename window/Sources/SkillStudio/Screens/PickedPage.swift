import SwiftUI

/// Several skills that are chosen together: one switch for all of them, and what can be done with their files in one change.
struct PickedPage: View {
    let skills: [Skill]
    let library: Library
    let history: History

    var body: some View {
        let place = Library.Place.many(skills.map(\.id))
        // One command is about this repo's skills or about those for every folder.
        let isMixed = Set(skills.map { $0.repo == nil }).count > 1
        let brought = skills.first(where: \.isOfPlugin)
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("\(skills.count) skills").font(.system(size: 24, weight: .semibold)).accessibilityAddTraits(.isHeader)
                    Text(skills.map(\.name).formatted(.list(type: .and))).foregroundStyle(.secondary).textSelection(.enabled)
                }
                SwitchRow(
                    name: "All agents", logo: nil, stand: library.together(skills),
                    // Where one is not known, all are not.
                    skill: (skills.first { !library.isKnown($0.id) } ?? skills[0]).id, place: place, library: library, history: history)
                    .fontWeight(.semibold)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 8)
                    .card()
                if let brought {
                    Text("\(brought.name) comes with a plugin, which only its agent updates and removes. To update, remove or export the others, choose them without it.").foregroundStyle(.secondary)
                } else if isMixed {
                    Text("Some of these are for every folder and some are only in this repo. To update or remove them, choose those of one kind.").foregroundStyle(.secondary)
                } else {
                    SkillActs(skills: skills, place: place, sources: skills.flatMap { $0.record?.sources ?? [] }, library: library, history: history)
                }
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(.horizontal, 32)
            .padding(.top, 4)
            .padding(.bottom, 32)
            .frame(maxWidth: .infinity)
        }
        .background(Color("Page"))
    }
}
