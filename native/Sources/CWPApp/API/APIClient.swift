import Foundation

/// Cliente REST de la API de CWP (backend embebido o NAS remoto).
/// Auth: JWT en Authorization: Bearer, guardado en Keychain como "cwp.jwt".
actor APIClient {
    var base = URL(string: "http://127.0.0.1:8003")!
    /// Perfil remoto opcional (NAS): cambia base a https://cwp.nostromo2122.synology.me
    var remoteProfile: String?

    private let session = URLSession.shared
    private let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    func health() async -> Bool {
        guard let (_, r) = try? await session.data(from: base.appendingPathComponent("health")),
              (r as? HTTPURLResponse)?.statusCode == 200 else { return false }
        return true
    }

    private func req(_ path: String, method: String = "GET", body: Encodable? = nil) throws -> URLRequest {
        var r = URLRequest(url: base.appendingPathComponent(path))
        r.httpMethod = method
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let token = KeychainStore.secret("cwp.jwt") {
            r.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        if let body {
            r.httpBody = try JSONEncoder().encode(AnyEncodable(body))
        }
        return r
    }

    func get<T: Decodable>(_ path: String, as: T.Type) async throws -> T {
        let (data, resp) = try await session.data(for: req(path))
        guard (resp as? HTTPURLResponse)?.statusCode == 200 else {
            throw StackError(msg: "\(path): HTTP \((resp as? HTTPURLResponse)?.statusCode ?? 0)")
        }
        return try decoder.decode(T.self, from: data)
    }

    func post<T: Decodable>(_ path: String, body: Encodable, as: T.Type) async throws -> T {
        let (data, resp) = try await session.data(for: try req(path, method: "POST", body: body))
        guard let code = (resp as? HTTPURLResponse)?.statusCode, (200..<300).contains(code) else {
            throw StackError(msg: "\(path): HTTP \((resp as? HTTPURLResponse)?.statusCode ?? 0)")
        }
        return try decoder.decode(T.self, from: data)
    }

    // MARK: - auth

    func login(email: String, password: String) async throws -> Bool {
        struct In: Encodable { let email: String; let password: String }
        struct Out: Decodable { let accessToken: String?; let access_token: String? }
        let out: Out = try await post("api/auth/login", body: In(email: email, password: password), as: Out.self)
        if let t = out.accessToken ?? out.access_token {
            KeychainStore.set("cwp.jwt", value: t)
            return true
        }
        return false
    }

    func logout() { KeychainStore.delete("cwp.jwt") }
}

/// Codable comodín para respuestas flexibles (el API evoluciona).
struct AnyEncodable: Encodable {
    let v: Encodable
    init(_ v: Encodable) { self.v = v }
    func encode(to e: Encoder) throws { try v.encode(to: e) }
}

// MARK: - DTOs tolerantes (campos opcionales; el API es la fuente)

struct AgentSummary: Decodable, Identifiable, Hashable {
    var id: String { slug ?? name ?? UUID().uuidString }
    var slug: String?
    var name: String?
    var status: String?
    var estado: String?
    var waiting: Bool?
    var working: Int?
}

struct Notice: Decodable, Identifiable {
    var id: Int?
    var tipo: String?
    var titulo: String?
    var mensaje: String?
    var agente: String?
    var leido: Bool?
    var createdAt: String?
}

struct SessionUsage: Decodable {
    var promptTokens: Int?
    var completionTokens: Int?
    var costUsd: Double?
    var sessionTotal: Int?
    var agentTotal: Int?
}

struct DashboardSummary: Decodable {
    var usage: Usage?
    var agentsTotal: Int?
    var agentsEnabled: Int?
    var mcpServers: Int?
    var mcpTools: Int?
    var skills: Int?
    var knowledgeAreas: Int?

    struct Usage: Decodable {
        var costUsd: Double?
        var llmCalls: Int?
        var promptTokens: Int?
        var completionTokens: Int?
        var avgLatencyMs: Int?
        var daily: [DailyPoint]?
        var unpricedDeployments: [String]?
    }
    struct DailyPoint: Decodable, Identifiable {
        var id: String { day ?? UUID().uuidString }
        var day: String?
        var calls: Int?
        var costUsd: Double?
    }
}
