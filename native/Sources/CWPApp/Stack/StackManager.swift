import Foundation

/// Proceso hijo supervisado: binario + args + env, stdout a fichero de log.
final class ManagedProcess {
    let name: String
    private var proc: Process?
    private let logURL: URL

    var isRunning: Bool { proc?.isRunning ?? false }
    var pid: Int32 { proc?.processIdentifier ?? -1 }

    init(name: String) {
        self.name = name
        self.logURL = Paths.log(name)
    }

    func run(_ executable: URL, _ args: [String], env: [String: String], workdir: URL? = nil) throws {
        let p = Process()
        p.executableURL = executable
        p.arguments = args
        p.environment = env
        if let workdir { p.currentDirectoryURL = workdir }
        let fh = try FileHandle(forWritingTo: { try? FileManager.default.removeItem(at: logURL); FileManager.default.createFile(atPath: logURL.path, contents: nil); return logURL }())
        p.standardOutput = fh
        p.standardError = fh
        p.terminationHandler = { _ in try? fh.close() }
        try p.run()
        proc = p
    }

    func terminate() {
        guard let proc, proc.isRunning else { return }
        proc.terminate()
        DispatchQueue.global().asyncAfter(deadline: .now() + 5) { if proc.isRunning { proc.interrupt() } }
    }
}

struct StackError: LocalizedError {
    let msg: String
    var errorDescription: String? { msg }
}

/// Orquesta los servicios del stack: postgres → redis → backend → MCPs → (mlx) → worker.
/// Los binarios viven en Paths.runtime (Contents/Runtime dentro del .app).
@MainActor
final class StackManager {
    private var procs: [ManagedProcess] = []
    private(set) var apiBase = URL(string: "http://127.0.0.1:8004")!

    let pgPort = 5434
    let redisPort = 6390

    private func proc(_ name: String) -> ManagedProcess {
        let p = ManagedProcess(name: name)
        procs.append(p)
        return p
    }

    func start(mode: String) async throws {
        var env = loadEnv()
        env["POSTGRES_PORT"] = "\(pgPort)"
        env["REDIS_PORT"] = "\(redisPort)"
        env["DATABASE_URL"] = env["DATABASE_URL"] ?? "postgresql+psycopg://cwp:cwp@127.0.0.1:\(pgPort)/cwp"
        env["REDIS_URL"] = env["REDIS_URL"] ?? "redis://127.0.0.1:\(redisPort)/0"
        env["RUNS_TICKER_ENABLED"] = "false"
        env["CWP_PACKAGES_DIR"] = env["CWP_PACKAGES_DIR"] ?? Paths.runtime.appendingPathComponent("app/paquetes").path
        env["DATOS_DIR"] = Paths.datos.path

        try startPostgres(env: env)
        try startRedis()
        try await startBackend(env: env)
        try startMCPs(env: env)
        if mode == "mlx" { try? startMLX(env: env) }
        try? startWorker(env: env)
    }

    func stop() async {
        for p in procs.reversed() { p.terminate() }
        procs.removeAll()
        // apagado limpio de postgres
        let pgctl = Paths.runtime.appendingPathComponent("postgres/bin/pg_ctl")
        if FileManager.default.fileExists(atPath: pgctl.path) {
            let p = Process()
            p.executableURL = pgctl
            p.arguments = ["-D", Paths.pgdata.path, "-m", "fast", "stop"]
            try? p.run(); p.waitUntilExit()
        }
    }

    // MARK: - servicios

    private func startPostgres(env: [String: String]) throws {
        let bin = Paths.runtime.appendingPathComponent("postgres/bin")
        let initdb = bin.appendingPathComponent("initdb")
        let pgctl = bin.appendingPathComponent("pg_ctl")
        guard FileManager.default.fileExists(atPath: pgctl.path) else {
            throw StackError(msg: "Falta PostgreSQL embebido en \(bin.path) (fase 1: provisioning del runtime)")
        }
        let initialized = FileManager.default.fileExists(atPath: Paths.pgdata.appendingPathComponent("PG_VERSION").path)
        if !initialized {
            try FileManager.default.createDirectory(at: Paths.pgdata, withIntermediateDirectories: true)
            let p = Process()
            p.executableURL = initdb
            p.arguments = ["-D", Paths.pgdata.path, "-U", "cwp", "-E", "UTF8", "--auth-local=trust"]
            try p.run(); p.waitUntilExit()
            guard p.terminationStatus == 0 else { throw StackError(msg: "initdb falló (ver \(Paths.logs.path))") }
        }
        try proc("postgres").run(pgctl, ["-D", Paths.pgdata.path, "-o", "-p \(pgPort)", "-l", Paths.log("postgres").path, "start"], env: env)
        try waitTCP(port: pgPort, timeout: 15)
    }

    private func startRedis() throws {
        let bin = Paths.runtime.appendingPathComponent("redis/bin/redis-server")
        guard FileManager.default.fileExists(atPath: bin.path) else { return } // Redis opcional: el ticker barre
        try proc("redis").run(bin, ["--port", "\(redisPort)", "--dir", Paths.support.path, "--save", "60", "1"], env: ProcessInfo.processInfo.environment)
        try? waitTCP(port: redisPort, timeout: 5)
    }

    private func startBackend(env: [String: String]) async throws {
        let python = Paths.runtime.appendingPathComponent("python/bin/python3")
        let backendDir = Paths.runtime.appendingPathComponent("app")
        guard FileManager.default.fileExists(atPath: python.path) else {
            throw StackError(msg: "Falta runtime Python embebido (fase 1: provisioning del runtime)")
        }
        var env2 = env
        env2["PYTHONPATH"] = backendDir.appendingPathComponent("backend").path
        env2["ENVIRONMENT"] = env2["ENVIRONMENT"] ?? "development"
        try proc("backend").run(python, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8004"], env: env2, workdir: backendDir)
        try await waitHTTP(apiBase.appendingPathComponent("health"), timeout: 60)
    }

    private func startMCPs(env: [String: String]) throws {
        let python = Paths.runtime.appendingPathComponent("python/bin/python3")
        let servers = Paths.runtime.appendingPathComponent("app/mcp-servers/servers")
        guard FileManager.default.fileExists(atPath: servers.path) else { return }
        let files = (try? FileManager.default.contentsOfDirectory(atPath: servers.path)) ?? []
        for f in files where f.hasSuffix("_server.py") {
            let name = String(f.dropLast(3))
            try? proc("mcp-\(name)").run(python, [servers.appendingPathComponent(f).path], env: env)
        }
    }

    private func startMLX(env: [String: String]) throws {
        let python = Paths.runtime.appendingPathComponent("python/bin/python3")
        // modelo por defecto: el primero de ~/Library/Application Support/CWP/models
        let models = (try? FileManager.default.contentsOfDirectory(atPath: Paths.modelsDir.path)) ?? []
        guard let model = models.first else {
            NSLog("[cwp] modo mlx sin modelo en \(Paths.modelsDir.path); se omite")
            return
        }
        try proc("mlx").run(python, ["-m", "mlx_lm.server", "--model", Paths.modelsDir.appendingPathComponent(model).path, "--port", "11434", "--host", "127.0.0.1"], env: env)
    }

    private func startWorker(env: [String: String]) throws {
        let python = Paths.runtime.appendingPathComponent("python/bin/python3")
        var env2 = env
        env2["RUNS_TICKER_ENABLED"] = "true"
        try proc("worker").run(python, ["-m", "app.worker"], env: env2, workdir: Paths.runtime.appendingPathComponent("app"))
    }

    // MARK: - helpers

    private func loadEnv() -> [String: String] {
        var env = ProcessInfo.processInfo.environment
        if let text = try? String(contentsOf: Paths.envFile, encoding: .utf8) {
            for line in text.split(separator: "\n") {
                let parts = line.split(separator: "=", maxSplits: 1)
                if parts.count == 2, parts[0].hasPrefix("#") == false {
                    env[String(parts[0])] = String(parts[1]).trimmingCharacters(in: .whitespaces)
                }
            }
        }
        if env["JWT_SECRET"] == nil { env["JWT_SECRET"] = KeychainStore.secret("JWT_SECRET") }
        if env["CWP_SECRETS_KEY"] == nil { env["CWP_SECRETS_KEY"] = KeychainStore.secret("CWP_SECRETS_KEY") }
        return env
    }

    private func waitTCP(port: Int, timeout: Int) throws {
        let deadline = Date().addingTimeInterval(TimeInterval(timeout))
        while Date() < deadline {
            if let s = socketConnect(port: port) { close(s); return }
            Thread.sleep(forTimeInterval: 0.3)
        }
        throw StackError(msg: "Puerto \(port) no responde")
    }

    private func waitHTTP(_ url: URL, timeout: Int) async throws {
        let deadline = Date().addingTimeInterval(TimeInterval(timeout))
        while Date() < deadline {
            if let (_, r) = try? await URLSession.shared.data(from: url),
               (r as? HTTPURLResponse)?.statusCode == 200 { return }
            try? await Task.sleep(for: .seconds(1))
        }
        throw StackError(msg: "\(url.path) no responde")
    }
}

private func socketConnect(port: Int) -> Int32? {
    var s = socket(AF_INET, SOCK_STREAM, 0)
    guard s >= 0 else { return nil }
    var addr = sockaddr_in()
    addr.sin_family = sa_family_t(AF_INET)
    addr.sin_port = UInt16(port).bigEndian
    addr.sin_addr.s_addr = INADDR_LOOPBACK.bigEndian
    let ok = withUnsafePointer(to: &addr) {
        $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(s, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) }
    }
    return ok == 0 ? s : { close(s); return nil }()
}
