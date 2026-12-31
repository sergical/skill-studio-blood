import Testing

@testable import SkillStudio

struct PaletteTests {
    @Test func `the words of a title come before those of a description, and all of them count`() {
        let palette = Palette(rows: [("report", "Write a report as a PDF"), ("make-pdf", "Print"), ("pdf", "Read a file"), ("paint", "Draw")].map { title, detail in
            .init(kind: .skill, title: title, detail: detail, symbol: "") {}
        })
        #expect(palette.found("pdf").map(\.title) == ["pdf", "make-pdf", "report"])
        #expect(palette.found("PDF write").map(\.title) == ["report"])
        #expect(palette.found(" ").count == 4)
    }
}
