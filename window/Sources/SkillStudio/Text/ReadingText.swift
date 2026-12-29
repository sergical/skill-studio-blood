import SwiftUI

/// Long text to read, in one text view, so that a selection can run over paragraphs, lists, tables and code.
struct ReadingText: NSViewRepresentable {
    let text: NSAttributedString

    func makeNSView(context: Context) -> Reader {
        // The older text system: only it lays out tables.
        let view = Reader(usingTextLayoutManager: false)
        view.isEditable = false
        view.isSelectable = true
        view.drawsBackground = false
        view.textContainerInset = .zero
        view.textContainer?.lineFragmentPadding = 0
        view.textContainer?.widthTracksTextView = true
        view.isVerticallyResizable = false
        view.setAccessibilityLabel("SKILL.md")
        view.linkTextAttributes = [.foregroundColor: NSColor.controlAccentColor, .cursor: NSCursor.pointingHand]
        return view
    }

    func updateNSView(_ view: Reader, context: Context) {
        if context.coordinator.shown !== text {
            context.coordinator.shown = text
            view.textStorage?.setAttributedString(text)
        }
    }

    func sizeThatFits(_ proposal: ProposedViewSize, nsView view: Reader, context: Context) -> CGSize? {
        guard let width = proposal.width, width > 0, width < .infinity, let container = view.textContainer, let layout = view.layoutManager
        else { return nil }
        container.size = NSSize(width: width, height: CGFloat.greatestFiniteMagnitude)
        layout.ensureLayout(for: container)
        return CGSize(width: width, height: ceil(layout.usedRect(for: container).height))
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator {
        var shown: NSAttributedString?
    }
}

/// A text view whose headings VoiceOver lists in its rotor and steps through.
final class Reader: NSTextView, NSAccessibilityCustomRotorItemSearchDelegate {
    private lazy var headings = NSAccessibilityCustomRotor(rotorType: .heading, itemSearchDelegate: self)

    override func accessibilityCustomRotors() -> [NSAccessibilityCustomRotor] { [headings] }

    func rotor(
        _ rotor: NSAccessibilityCustomRotor, resultFor search: NSAccessibilityCustomRotor.SearchParameters
    ) -> NSAccessibilityCustomRotor.ItemResult? {
        guard let text = textStorage else { return nil }
        var found: [NSRange] = []
        text.enumerateAttribute(.heading, in: NSRange(location: 0, length: text.length)) { mark, range, _ in
            let words = (text.string as NSString).substring(with: range)
            if mark != nil, search.filterString.isEmpty || words.localizedStandardContains(search.filterString) { found.append(range) }
        }
        let now = search.currentItem?.targetRange
        let next =
            switch search.searchDirection {
            case .previous: found.last { $0.location < now?.location ?? text.length }
            default: found.first { $0.location > now?.location ?? -1 }
            }
        guard let next else { return nil }
        let result = NSAccessibilityCustomRotor.ItemResult(targetElement: self)
        result.targetRange = next
        result.customLabel = (text.string as NSString).substring(with: next)
        return result
    }
}
