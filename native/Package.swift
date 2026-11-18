// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "CWPApp",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "CWPApp", targets: ["CWPApp"])],
    targets: [
        .executableTarget(
            name: "CWPApp",
            path: "Sources/CWPApp",
            linkerSettings: [.linkedFramework("WebKit")]
        )
    ]
)
