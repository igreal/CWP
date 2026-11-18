import Foundation

enum Paths {
    /// ~/Library/Application Support/CWP
    static var support: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let dir = base.appendingPathComponent("CWP", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    static var pgdata: URL { support.appendingPathComponent("pgdata", isDirectory: true) }
    static var datos: URL { support.appendingPathComponent("datos", isDirectory: true) }
    static var logs: URL { support.appendingPathComponent("logs", isDirectory: true) }
    static var envFile: URL { support.appendingPathComponent(".env.local") }
    static var modelsDir: URL { support.appendingPathComponent("models", isDirectory: true) }

    /// Contents/Runtime dentro del bundle (o ../Runtime en desarrollo).
    static var runtime: URL {
        let exe = Bundle.main.executableURL?.deletingLastPathComponent()
        // Válido solo si contiene los binarios (el bundle puede traer el dir vacío).
        if let exe, FileManager.default.fileExists(
            atPath: exe.appendingPathComponent("../Runtime/postgres/bin/pg_ctl").path) {
            return exe.appendingPathComponent("../Runtime").standardizedFileURL
        }
        // fallback de desarrollo: native/runtime junto al package
        return URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("runtime", isDirectory: true)
    }

    static func log(_ name: String) -> URL {
        try? FileManager.default.createDirectory(at: logs, withIntermediateDirectories: true)
        return logs.appendingPathComponent("\(name).log")
    }
}
