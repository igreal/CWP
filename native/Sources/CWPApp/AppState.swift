import Foundation
import SwiftUI

@MainActor
final class AppState: ObservableObject {
    enum StackStatus: String {
        case stopped = "Parado"
        case starting = "Arrancando"
        case running = "En marcha"
        case degraded = "Degradado"
        case stopping = "Parando"
        case failed = "Fallo"
    }

    @Published var status: StackStatus = .stopped
    @Published var apiHealthy = false
    @Published var llmMode: String = "cloud"   // "cloud" | "mlx"
    @Published var lastError: String?
    @Published var showOnboarding = false

    let stack = StackManager()
    let api = APIClient()
    private var healthTask: Task<Void, Never>?

    var statusIcon: String {
        switch status {
        case .running: apiHealthy ? "checkmark.circle.fill" : "circle.badge.exclamationmark"
        case .starting, .stopping: "circle.dotted"
        case .degraded: "exclamationmark.triangle.fill"
        case .stopped: "circle"
        case .failed: "xmark.octagon.fill"
        }
    }

    func start() async {
        guard status == .stopped || status == .failed else { return }
        status = .starting
        do {
            try await stack.start(mode: llmMode)
            status = .running
            startHealthLoop()
        } catch {
            status = .failed
            lastError = error.localizedDescription
        }
    }

    func stop() async {
        status = .stopping
        healthTask?.cancel()
        await stack.stop()
        status = .stopped
        apiHealthy = false
    }

    func restart() async { await stop(); await start() }

    private func startHealthLoop() {
        healthTask?.cancel()
        healthTask = Task { [weak self] in
            while !Task.isCancelled {
                guard let self else { return }
                self.apiHealthy = await self.api.health()
                try? await Task.sleep(for: .seconds(10))
            }
        }
    }
}
