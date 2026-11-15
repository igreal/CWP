import SwiftUI

/// Inbox nativo: panel de agentes + bandeja de avisos + chat embebido.
struct InboxView: View {
    @EnvironmentObject var app: AppState
    @State private var agents: [AgentSummary] = []
    @State private var notices: [Notice] = []
    @State private var selected: AgentSummary?
    @State private var filter = ""

    var filtered: [AgentSummary] {
        filter.isEmpty ? agents : agents.filter { ($0.name ?? $0.slug ?? "").localizedCaseInsensitiveContains(filter) }
    }

    var body: some View {
        NavigationSplitView {
            VStack {
                TextField("Buscar agente…", text: $filter)
                    .textFieldStyle(.roundedBorder).padding(8)
                List(filtered, selection: $selected) { a in
                    HStack {
                        Circle().fill(color(a)).frame(width: 8, height: 8)
                        Text(a.name ?? a.slug ?? "?").lineLimit(1)
                        Spacer()
                        if a.waiting == true { Text("te espera").font(.caption2).foregroundStyle(.orange) }
                    }
                    .tag(a)
                }
            }
            .navigationSplitViewColumnWidth(280)
        } detail: {
            if let selected {
                ChatView(agentSlug: selected.slug ?? selected.id, agentName: selected.name ?? selected.id)
            } else {
                VStack(spacing: 16) {
                    Text("Selecciona un agente").foregroundStyle(.secondary)
                    List(notices.prefix(30)) { n in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(n.titulo ?? n.tipo ?? "aviso").font(.callout).bold()
                            Text(n.mensaje ?? "").font(.caption).foregroundStyle(.secondary).lineLimit(2)
                        }
                    }
                }
                .padding()
            }
        }
        .task { await reload() }
        .toolbar { ToolbarItem { Button("Actualizar") { Task { await reload() } } } }
    }

    private func color(_ a: AgentSummary) -> Color {
        let s = (a.estado ?? a.status ?? "").lowercased()
        if s.contains("espera") || a.waiting == true { return .orange }
        if s.contains("trabaj") || s.contains("running") { return .blue }
        if s.contains("pausa") { return .gray }
        return .green
    }

    private func reload() async {
        agents = (try? await app.api.get("api/agentes", as: [AgentSummary].self)) ?? []
        notices = (try? await app.api.get("api/bandeja", as: [Notice].self)) ?? []
    }
}
