import SwiftUI

/// Automatic, Only when I ask, Off. The Mac's own control, because it already tells VoiceOver that it is a group of
/// choices and which one is taken, and because one part of it can be closed.
struct WantSwitch: NSViewRepresentable {
    let label: String
    let stand: any Stand
    /// Whether `stand.state` still holds. If not, no part is taken.
    let isSure: Bool
    let press: (Want) -> Void

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeNSView(context: Context) -> NSSegmentedControl {
        let control = NSSegmentedControl(
            labels: Want.choices.map(\.title), trackingMode: .selectOne, target: context.coordinator, action: #selector(Coordinator.pressed))
        control.segmentDistribution = .fit
        control.setContentHuggingPriority(.required, for: .horizontal)
        control.setContentCompressionResistancePriority(.required, for: .horizontal)
        return control
    }

    func updateNSView(_ control: NSSegmentedControl, context: Context) {
        context.coordinator.view = self
        control.setAccessibilityLabel(label)
        for (at, want) in Want.choices.enumerated() {
            let isOpen = stand.can.contains(want)
            control.setEnabled(isOpen, forSegment: at)
            control.setToolTip(isOpen ? nil : stand.why, forSegment: at)
        }
        context.coordinator.showState(on: control)
    }

    final class Coordinator: NSObject {
        var view: WantSwitch?

        @objc func pressed(_ control: NSSegmentedControl) {
            guard let view, Want.choices.indices.contains(control.selectedSegment) else { return }
            let want = Want.choices[control.selectedSegment]
            // The control has moved by itself. It goes back until the program says that the skill has changed.
            showState(on: control)
            view.press(want)
        }

        func showState(on control: NSSegmentedControl) {
            let state = view.flatMap { $0.isSure ? $0.stand.state : nil }
            control.selectedSegment = state.flatMap(Want.choices.firstIndex) ?? -1
        }
    }
}
