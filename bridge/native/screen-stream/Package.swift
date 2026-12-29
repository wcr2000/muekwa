// swift-tools-version:5.9
// The macOS screen stream helper for bridge/muekwa_bridge/screen_stream.py. Build: scripts/build-screen-stream.sh
import PackageDescription

let package = Package(
    name: "muekwa-screen-stream",
    platforms: [.macOS(.v14)],
    targets: [
        .target(name: "CShim", path: "Sources/CShim"),
        .executableTarget(name: "muekwa-screen-stream", dependencies: ["CShim"],
                          path: "Sources/muekwa-screen-stream"),
    ]
)
