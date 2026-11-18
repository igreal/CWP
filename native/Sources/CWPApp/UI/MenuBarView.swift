import SwiftUI

/// Menú de la barra: estado del stack, arrancar/parar, abrir superficies.
struct MenuBarView: View {
    @EnvironmentObject var app: AppState
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Circle().fill(color).frame(width: 9, height: 9)
                Text("CWP · \(app.status.rawValue)").font(.headline)
                Spacer()
                Text(app.apiHealthy ? "API OK" : "API —").font(.caption).foregroundStyle(.secondary)
            }
            if let err = app.lastError {
                Text(err).font(.caption).foregroundStyle(.red).lineLimit(3)
            }
            Divider()
            HStack {
                Button("Arrancar") { Task { await app.start() } }
                    .disabled(app.status != .stopped && app.status != .failed)
                Button("Parar") { Task { await app.stop() } }
                    .disabled(app.status != .running && app.status != .degraded)
                Button("Reiniciar") { Task { await app.restart() } }
                    .disabled(app.status != .running && app.status != .degraded)
            }
            Picker("LLM", selection: $app.llmMode) {
                Text("Nube").tag("cloud")
                Text("Local (MLX)").tag("mlx")
            }
            .pickerStyle(.segmented)
            .disabled(app.status == .running)
            Divider()
            Button("Consola (web)") { openWindow(id: "console") }
            Button("Inbox") { openWindow(id: "inbox") }.disabled(!app.apiHealthy)
            Button("Centro de mando") { openWindow(id: "dashboard") }.disabled(!app.apiHealthy)
            Button("Onboarding") { openWindow(id: "onboarding") }
            Divider()
            Button("Salir") { Task { await app.stop(); NSApp.terminate(nil) } }
        }
        .padding(12)
        .frame(width: 300)
    }

    private var color: Color {
        switch app.status {
        case .running: app.apiHealthy ? .green : .orange
        case .starting, .stopping: .yellow
        case .degraded: .orange
        case .failed: .red
        case .stopped: .gray
        }
    }
}
