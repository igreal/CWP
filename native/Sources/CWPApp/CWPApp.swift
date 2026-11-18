import SwiftUI

@main
struct CWPApp: App {
    @StateObject private var app = AppState()

    var body: some Scene {
        // App de barra de menú + ventanas. LSUIElement en Info.plist.
        MenuBarExtra("CWP", systemImage: app.statusIcon) {
            MenuBarView()
                .environmentObject(app)
        }
        .menuBarExtraStyle(.window)

        WindowGroup("CWP", id: "console") {
            ConsoleWindow()
                .environmentObject(app)
        }
        .defaultSize(width: 1280, height: 840)

        WindowGroup("Centro de mando", id: "dashboard") {
            DashboardView()
                .environmentObject(app)
        }
        .defaultSize(width: 1024, height: 720)

        WindowGroup("Inbox", id: "inbox") {
            InboxView()
                .environmentObject(app)
        }
        .defaultSize(width: 1180, height: 780)

        Window("Onboarding", id: "onboarding") {
            OnboardingView()
                .environmentObject(app)
        }
        .windowResizability(.contentSize)
    }
}
