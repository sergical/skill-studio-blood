import AppKit

extension NSAttributedString.Key {
    /// Marks the words of a heading, so that VoiceOver can go from one to the next.
    static let heading = Self("SkillStudioHeading")
}

/// SKILL.md as formatted text. Apple's parser in Foundation reads it; this file draws what it found.
enum Markdown {
    @concurrent
    nonisolated static func parse(_ source: String) async -> AttributedString {
        let options = AttributedString.MarkdownParsingOptions(interpretedSyntax: .full, failurePolicy: .returnPartiallyParsedIfPossible)
        return (try? AttributedString(markdown: source, options: options)) ?? AttributedString(source)
    }

    static func draw(_ parsed: AttributedString) -> NSAttributedString {
        var drawing = Drawing()
        for (intent, range) in parsed.runs[\.presentationIntent] {
            drawing.add(parsed[range], as: intent?.components ?? [])
        }
        return drawing.finished()
    }
}

/// Puts the blocks of a text one under the other.
private struct Drawing {
    private typealias Part = PresentationIntent.IntentType

    private let out = NSMutableAttributedString()
    private var begunItems: Set<Int> = []
    private var quotes: [Int: NSTextBlock] = [:]
    private var table: (id: Int, block: NSTextTable, columns: [PresentationIntent.TableColumn], next: Int)?

    private static let size = NSFont.systemFontSize
    private static let body = NSFont.systemFont(ofSize: size)
    private static let indent: CGFloat = 22

    /// `parts` goes from the inside out: a paragraph, then the item it is in, then the list.
    mutating func add(_ text: AttributedSubstring, as parts: [PresentationIntent.IntentType]) {
        var font = Self.body
        var color = NSColor.labelColor
        let style = NSMutableParagraphStyle()
        style.lineSpacing = 4
        style.paragraphSpacing = 10
        var blocks: [NSTextBlock] = []
        var marker: String?
        var level = 0
        var cell: (row: Int, column: Int)?
        var isHeading = false

        for (at, part) in parts.enumerated() {
            switch part.kind {
            case .header(let rank):
                isHeading = true
                font = .systemFont(ofSize: Self.size + [5, 3, 1][min(rank, 3) - 1], weight: .semibold)
                style.lineSpacing = 0
                style.paragraphSpacing = 6
                style.paragraphSpacingBefore = out.length == 0 ? 0 : 12
            case .listItem(let number):
                level += 1
                if level == 1, begunItems.insert(part.identity).inserted {
                    let isOrdered = parts.dropFirst(at + 1).first.map { if case .orderedList = $0.kind { true } else { false } } ?? false
                    marker = isOrdered ? "\(number)." : "•"
                }
            case .codeBlock:
                font = .monospacedSystemFont(ofSize: Self.size - 1, weight: .regular)
                style.lineSpacing = 3
                style.paragraphSpacing = 0
                blocks.append(CodeBlock())
            case .blockQuote:
                color = .secondaryLabelColor
                let quote = quotes[part.identity] ?? QuoteBlock()
                quotes[part.identity] = quote
                blocks.append(quote)
            case .thematicBreak:
                blocks.append(RuleBlock())
            case .tableCell(let column):
                cell = (cell?.row ?? 0, column)
            case .tableHeaderRow:
                cell?.row = 0
                font = .systemFont(ofSize: Self.size, weight: .semibold)
            case .tableRow(let row):
                cell?.row = row
            case .table(let columns):
                if table?.id != part.identity {
                    endTable()
                    table = (part.identity, NSTextTable(), columns, 0)
                    table?.block.numberOfColumns = columns.count
                }
            default: break
            }
        }

        if let cell, let columns = table?.columns {
            // The parser leaves empty cells out.
            fillCells(upTo: cell.row * columns.count + cell.column)
            addCell(inline(text, font: font, color: color), at: cell.row * columns.count + cell.column)
            return
        }
        endTable()

        if level > 0 {
            let edge = CGFloat(level) * Self.indent
            style.headIndent = edge
            style.firstLineHeadIndent = marker == nil ? edge : edge - Self.indent + 6
            style.tabStops = [NSTextTab(textAlignment: .left, location: edge)]
            style.paragraphSpacing = 5
        }
        style.textBlocks = blocks.reversed()

        let block = NSMutableAttributedString()
        if let marker {
            block.append(NSAttributedString(string: "\(marker)\t", attributes: [.font: Self.body, .foregroundColor: NSColor.secondaryLabelColor]))
        }
        let isRule = blocks.contains { $0 is RuleBlock }
        let words = isRule ? NSMutableAttributedString(string: " ") : inline(text, font: font, color: color)
        while words.string.hasSuffix("\n") { words.deleteCharacters(in: NSRange(location: words.length - 1, length: 1)) }
        // The parser leaves the boxes of a task list as text.
        for (box, sign) in [("[ ] ", "☐"), ("[x] ", "☑"), ("[X] ", "☑")] where marker != nil && words.string.hasPrefix(box) {
            words.deleteCharacters(in: NSRange(location: 0, length: 4))
            block.replaceCharacters(in: NSRange(location: 0, length: block.length - 1), with: sign)
        }
        if isHeading { words.addAttribute(.heading, value: true, range: NSRange(location: 0, length: words.length)) }
        block.append(words)
        put(block, style)
    }

    mutating func finished() -> NSAttributedString {
        endTable()
        if out.string.hasSuffix("\n") { out.deleteCharacters(in: NSRange(location: out.length - 1, length: 1)) }
        return out
    }

    private func put(_ block: NSMutableAttributedString, _ style: NSParagraphStyle) {
        block.append(NSAttributedString(string: "\n", attributes: [.font: Self.body]))
        block.addAttribute(.paragraphStyle, value: style, range: NSRange(location: 0, length: block.length))
        out.append(block)
    }

    // MARK: Tables

    private mutating func addCell(_ text: NSMutableAttributedString, at index: Int) {
        guard let table else { return }
        let (row, column) = index.quotientAndRemainder(dividingBy: table.columns.count)
        let block = NSTextTableBlock(table: table.block, startingRow: row, rowSpan: 1, startingColumn: column, columnSpan: 1)
        block.setBorderColor(.separatorColor)
        block.setWidth(1, type: .absoluteValueType, for: .border, edge: .maxY)
        for edge in [NSRectEdge.minY, .maxY] { block.setWidth(6, type: .absoluteValueType, for: .padding, edge: edge) }
        block.setWidth(column == 0 ? 0 : 12, type: .absoluteValueType, for: .padding, edge: .minX)
        block.setWidth(12, type: .absoluteValueType, for: .padding, edge: .maxX)
        let style = NSMutableParagraphStyle()
        style.textBlocks = [block]
        style.lineSpacing = 2
        style.alignment = switch table.columns[column].alignment {
        case .center: .center
        case .right: .right
        default: .left
        }
        put(text, style)
        self.table?.next = index + 1
    }

    private mutating func fillCells(upTo index: Int) {
        while let next = table?.next, next < index { addCell(NSMutableAttributedString(), at: next) }
    }

    private mutating func endTable() {
        guard let table else { return }
        let columns = table.columns.count
        fillCells(upTo: (table.next + columns - 1) / columns * columns)
        self.table = nil
        // A paragraph after a table takes no space before it by itself.
        let gap = NSMutableParagraphStyle()
        gap.maximumLineHeight = 10
        put(NSMutableAttributedString(), gap)
    }

    // MARK: Words

    private func inline(_ text: AttributedSubstring, font: NSFont, color: NSColor) -> NSMutableAttributedString {
        let out = NSMutableAttributedString()
        for run in text.runs {
            var words = String(text[run.range].characters)
            var attributes: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color]
            let intent = run.inlinePresentationIntent ?? []
            var traits: NSFontDescriptor.SymbolicTraits = []
            if intent.contains(.stronglyEmphasized) { traits.insert(.bold) }
            if intent.contains(.emphasized) { traits.insert(.italic) }
            if !traits.isEmpty {
                let descriptor = font.fontDescriptor.withSymbolicTraits(font.fontDescriptor.symbolicTraits.union(traits))
                attributes[.font] = NSFont(descriptor: descriptor, size: font.pointSize)
            }
            if intent.contains(.code) {
                attributes[.font] = NSFont.monospacedSystemFont(ofSize: font.pointSize - 1, weight: traits.contains(.bold) ? .semibold : .regular)
                attributes[.backgroundColor] = NSColor.quaternarySystemFill
            }
            if intent.contains(.strikethrough) { attributes[.strikethroughStyle] = NSUnderlineStyle.single.rawValue }
            // Agents read tags as words, so they are shown and not obeyed.
            if intent.contains(.inlineHTML) || intent.contains(.blockHTML) { attributes[.foregroundColor] = NSColor.secondaryLabelColor }
            if intent.contains(.softBreak) { words = " " }
            if intent.contains(.lineBreak) { words = "\u{2028}" }
            if intent.contains(.blockHTML) { words = words.trimmingCharacters(in: .newlines).replacing("\n", with: "\u{2028}") }
            if let link = run.link {
                // Only a web page can open. A link to a file beside SKILL.md shows where it leads.
                if ["http", "https"].contains(link.scheme) { attributes[.link] = link } else { attributes[.foregroundColor] = NSColor.controlAccentColor }
                attributes[.toolTip] = link.absoluteString
            }
            out.append(NSAttributedString(string: words, attributes: attributes))
        }
        return out
    }
}

/// Code on a soft round plate.
private nonisolated final class CodeBlock: NSTextBlock {
    override init() {
        super.init()
        // Without a width of its own a block is not laid out at all.
        setContentWidth(100, type: .percentageValueType)
        for edge in [NSRectEdge.minX, .maxX] { setWidth(12, type: .absoluteValueType, for: .padding, edge: edge) }
        for edge in [NSRectEdge.minY, .maxY] { setWidth(10, type: .absoluteValueType, for: .padding, edge: edge) }
        for edge in [NSRectEdge.minY, .maxY] { setWidth(6, type: .absoluteValueType, for: .margin, edge: edge) }
    }

    required init?(coder: NSCoder) { nil }

    override func drawBackground(withFrame frame: NSRect, in view: NSView?, characterRange: NSRange, layoutManager: NSLayoutManager) {
        NSColor.quaternarySystemFill.setFill()
        NSBezierPath(roundedRect: frame.insetBy(dx: 0, dy: 6), xRadius: 8, yRadius: 8).fill()
    }
}

private nonisolated final class QuoteBlock: NSTextBlock {
    override init() {
        super.init()
        setContentWidth(100, type: .percentageValueType)
        setWidth(3, type: .absoluteValueType, for: .border, edge: .minX)
        setBorderColor(.separatorColor)
        setWidth(12, type: .absoluteValueType, for: .padding, edge: .minX)
        setWidth(6, type: .absoluteValueType, for: .margin, edge: .minY)
        setWidth(10, type: .absoluteValueType, for: .margin, edge: .maxY)
    }

    required init?(coder: NSCoder) { nil }
}

private nonisolated final class RuleBlock: NSTextBlock {
    override init() {
        super.init()
        setContentWidth(100, type: .percentageValueType)
        setWidth(1, type: .absoluteValueType, for: .border, edge: .maxY)
        setBorderColor(.separatorColor)
        setWidth(14, type: .absoluteValueType, for: .margin, edge: .maxY)
    }

    required init?(coder: NSCoder) { nil }
}
