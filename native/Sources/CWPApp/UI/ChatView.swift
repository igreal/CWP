import SwiftUI

/// Chat nativo con un agente + línea de consumo de tokens (turno + sesión).
struct ChatView: View {
    let agentSlug: String
    let agentName: String

    @EnvironmentObject var app: AppState
    @State private var messages: [Msg] = []
    @State private var input = ""
    @State private var usage: SessionUsage?
    @State private var sending = false

    struct Msg: Identifiable {
        let id = UUID()
        let role: String
        let text: String
    }

    var body: some View {
        VStack(spacing: 0) {
            List(messages) { m in
                HStack(alignment: .top) {
                    if m.role == "user" { Spacer() }
                    Text(m.text)
                        .padding(10)
                        .background(m.role == "user" ? Color.accentColor.opacity(0.15) : Color.gray.opacity(0.12))
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                        .frame(maxWidth: 560, alignment: m.role == "user" ? .trailing : .leading)
                    if m.role != "user" { Spacer() }
                }
                .listRowSeparator(.hidden)
            }
            if let usage { usageLine(usage) }
            HStack {
                TextField("Mensaje para \(agentName)…", text: $input, axis: .vertical)
                    .textFieldStyle(.roundedBorder)
                    .lineLimit(1...5)
                    .onSubmit { send() }
                Button(sending ? "…" : "Enviar") { send() }
                    .buttonStyle(.borderedProminent)
                    .disabled(input.trimmingCharacters(in: .whitespaces).isEmpty || sending)
            }
            .padding(10)
        }
    }

    private func usageLine(_ u: SessionUsage) -> some View {
        HStack(spacing: 12) {
            Label("\(u.promptTokens ?? 0) in", systemImage: "arrow.up")
            Label("\(u.completionTokens ?? 0) out", systemImage: "arrow.down")
            if let c = u.costUsd { Text(String(format: "%.4f $ turno", c)) }
            if let t = u.agentTotal { Text("\(t) total agente") }
            Spacer()
        }
        .font(.caption.monospaced())
        .foregroundStyle(.secondary)
        .padding(.horizontal, 12).padding(.vertical, 6)
        .background(.bar)
    }

    private func send() {
        let text = input
        input = ""
        sending = true
        messages.append(Msg(role: "user", text: text))
        Task {
            struct Out: Decodable { let reply: String?; let text: String?; let content: String? }
            do {
                let out = try await app.api.post("api/inbox/agentes/\(agentSlug)/mensaje",
                                                 body: ["mensaje": text], as: Out.self)
                messages.append(Msg(role: "agent", text: out.reply ?? out.text ?? out.content ?? "…"))
            } catch {
                messages.append(Msg(role: "agent", text: "⚠ \(error.localizedDescription)"))
            }
            usage = try? await app.api.get("api/inbox/sessions/\(agentSlug)/usage", as: SessionUsage.self)
            sending = false
        }
    }
}
