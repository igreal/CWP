import SwiftUI
import WebKit

/// Consola web completa en WKWebView mientras las superficies nativas crecen.
/// Apunta a la URL de consola configurada (local :5179 o NAS remota).
struct ConsoleWindow: View {
    @EnvironmentObject var app: AppState
    @AppStorage("console.url") private var consoleURL = "http://127.0.0.1:5179"

    var body: some View {
        WebView(url: URL(string: consoleURL))
            .ignoresSafeArea()
            .toolbar {
                ToolbarItem(placement: .principal) {
                    TextField("URL", text: $consoleURL)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 320)
                        .onSubmit { }
                }
            }
    }
}

struct WebView: NSViewRepresentable {
    let url: URL?

    func makeNSView(context: Context) -> WKWebView {
        let wv = WKWebView()
        wv.setValue(false, forKey: "drawsBackground")
        return wv
    }

    func updateNSView(_ wv: WKWebView, context: Context) {
        guard let url, wv.url != url else { return }
        wv.load(URLRequest(url: url))
    }
}
