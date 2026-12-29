import SwiftUI

/// Automatic, Only when I ask, Off. The Mac's own control, because it already tells VoiceOver that it is a group of
/// choices and which one is taken, and because one part of it can be closed.
struct WantSwitch: NSViewRepresentable {
    let label: String
    let stand: Stand
    let press: (Want) -> Void

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeNSView(context: Context) -> NSSegmentedControl {
        let control = NSSegmentedControl(
            labels: Want.allCases.map(\.title), trackingMode: .selectOne, target: context.coordinator, action: #selector(Coordinator.pressed))
        control.segmentDistribution = .fit
        control.setContentHuggingPriority(.required, for: .horizontal)
        control.setContentCompressionResistancePriority(.required, for: .horizontal)
        return control
    }

    func updateNSView(_ control: NSSegmentedControl, context: Context) {
        context.coordinator.view = self
        control.setAccessibilityLabel(label)
        for (at, want) in Want.allCases.enumerated() {
            let isOpen = stand.can.contains(want)
            control.setEnabled(isOpen, forSegment: at)
            control.setToolTip(isOpen ? nil : stand.why, forSegment: at)
        }
        context.coordinator.showState(on: control)
    }

    final class Coordinator: NSObject {
        var view: WantSwitch?

        @objc func pressed(_ control: NSSegmentedControl) {
            guard let view, Want.allCases.indices.contains(control.selectedSegment) else { return }
            let want = Want.allCases[control.selectedSegment]
            // The control has moved by itself. It goes back until the program says that the skill has changed.
            showState(on: control)
            view.press(want)
        }

        func showState(on control: NSSegmentedControl) {
            control.selectedSegment = view?.stand.state.flatMap(Want.allCases.firstIndex) ?? -1
        }
    }
}
