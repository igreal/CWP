import SwiftUI

/// Primer arranque: secretos a Keychain, .env.local mínimo y LLM (nube o MLX).
struct OnboardingView: View {
    @EnvironmentObject var app: AppState
    @Environment(\.dismissWindow) private var dismiss

    @State private var empresa = ""
    @State private var adminEmail = ""
    @State private var llmProvider = "gemini"
    @State private var apiKey = ""
    @State private var useMLX = false
    @State private var saved = false

    var body: some View {
        Form {
            Text("Configuración inicial de CWP").font(.title2).bold()
            Section("Empresa") {
                TextField("Nombre de la empresa", text: $empresa)
                TextField("Email del administrador", text: $adminEmail)
            }
            Section("IA") {
                Toggle("Modelos locales con MLX (Apple Silicon)", isOn: $useMLX)
                if !useMLX {
                    Picker("Proveedor", selection: $llmProvider) {
                        Text("Gemini").tag("gemini"); Text("Qwen").tag("qwen")
                        Text("OpenAI").tag("openai"); Text("OpenRouter").tag("openrouter")
                    }
                    SecureField("API key", text: $apiKey)
                } else {
                    Text("Los modelos se descargan a ~/Library/Application Support/CWP/models y se sirven con mlx_lm.server :11434.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            HStack {
                Button("Cancelar") { dismiss() }
                Spacer()
                Button(saved ? "Guardado ✓" : "Guardar y arrancar") { save() }
                    .buttonStyle(.borderedProminent)
                    .disabled(empresa.isEmpty || adminEmail.isEmpty || (!useMLX && apiKey.isEmpty))
            }
        }
        .formStyle(.grouped)
        .frame(width: 520)
        .padding()
    }

    private func save() {
        KeychainStore.ensure("JWT_SECRET")
        KeychainStore.ensure("CWP_SECRETS_KEY")
        if !apiKey.isEmpty { KeychainStore.set("CWP_LLM_KEY", value: apiKey) }
        var env = """
        ENVIRONMENT=development
        APP_SECURITY_MODE=production
        CWP_SEED_DEMO_USERS=0
        CWP_ORG_NAME=\(empresa)
        LLM_PROVIDER=\(useMLX ? "local" : "cloud")
        LLM_DEFAULT_REF=\(useMLX ? "local:mlx" : "\(llmProvider):default")
        """
        if !useMLX { env += "\n\(llmProvider.uppercased())_API_KEY=\(apiKey)" }
        try? env.write(to: Paths.envFile, atomically: true, encoding: .utf8)
        app.llmMode = useMLX ? "mlx" : "cloud"
        saved = true
        Task { await app.start(); dismiss() }
    }
}
