import SwiftUI
import Charts

/// Centro de mando nativo: KPIs + tendencia con Swift Charts.
struct DashboardView: View {
    @EnvironmentObject var app: AppState
    @State private var summary: DashboardSummary?
    @State private var window = "7d"

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    Text("Centro de mando").font(.title2).bold()
                    Spacer()
                    Picker("", selection: $window) {
                        Text("Hoy").tag("hoy"); Text("7 días").tag("7d")
                        Text("30 días").tag("30d"); Text("Mes").tag("mes")
                    }
                    .pickerStyle(.segmented).frame(width: 300)
                    .onChange(of: window) { _, _ in Task { await reload() } }
                }
                if let u = summary?.usage {
                    HStack(spacing: 12) {
                        kpi("Coste estimado", String(format: "%.2f $", u.costUsd ?? 0), "\(u.llmCalls ?? 0) llamadas")
                        kpi("Tokens in", fmt(u.promptTokens), "")
                        kpi("Tokens out", fmt(u.completionTokens), "")
                        kpi("Latencia media", "\(u.avgLatencyMs ?? 0) ms", "")
                    }
                    if let daily = u.daily, !daily.isEmpty {
                        Text("Actividad diaria").font(.headline)
                        Chart(daily) { d in
                            AreaMark(x: .value("Día", d.day ?? ""), y: .value("Coste", d.costUsd ?? 0))
                                .foregroundStyle(.blue.opacity(0.25))
                            LineMark(x: .value("Día", d.day ?? ""), y: .value("Coste", d.costUsd ?? 0))
                        }
                        .frame(height: 180)
                    }
                    if let un = u.unpricedDeployments, !un.isEmpty {
                        Text("Sin tarifa: \(un.joined(separator: ", ")) — no suman al coste.")
                            .font(.caption).foregroundStyle(.orange)
                    }
                }
                if let s = summary {
                    HStack(spacing: 12) {
                        kpi("Agentes", "\(s.agentsEnabled ?? 0)/\(s.agentsTotal ?? 0)", "activos")
                        kpi("Herramientas", "\(s.mcpTools ?? 0)", "\(s.mcpServers ?? 0) conectores")
                        kpi("Capacidades", "\(s.skills ?? 0)", "publicadas")
                        kpi("Conocimiento", "\(s.knowledgeAreas ?? 0)", "áreas")
                    }
                }
            }
            .padding(20)
        }
        .task { await reload() }
        .toolbar { ToolbarItem { Button("Actualizar") { Task { await reload() } } } }
    }

    private func kpi(_ t: String, _ v: String, _ hint: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(t).font(.caption).foregroundStyle(.secondary)
            Text(v).font(.title3).bold().monospacedDigit()
            if !hint.isEmpty { Text(hint).font(.caption2).foregroundStyle(.tertiary) }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.quaternary.opacity(0.5))
        .clipShape(RoundedRectangle(cornerRadius: 10))
    }

    private func fmt(_ n: Int?) -> String {
        guard let n else { return "0" }
        return n >= 1_000_000 ? String(format: "%.1fM", Double(n)/1e6)
             : n >= 1_000 ? String(format: "%.1fK", Double(n)/1e3) : "\(n)"
    }

    private func reload() async {
        summary = try? await app.api.get("api/dashboard?ventana=\(window)", as: DashboardSummary.self)
    }
}
