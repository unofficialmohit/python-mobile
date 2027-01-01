// swift-tools-version: 6.0
// Generated from versions.toml by `uv run python-mobile-tools render`. Do not edit.
import PackageDescription

let releases = "https://github.com/unofficialmohit/python-mobile/releases/download/0.2.0"
let checksums: [String: String] = ["Python": "95a9e7b4705db12cdce4ac71f5321e5987c72923e8839fc1bf1dec510c97e744"]

/// The published binary, or the one in build/ while there is no release yet. Setting PYTHON_MOBILE_LOCAL selects the
/// local one too, which is how this repository tests a change before releasing it.
func binary(_ name: String) -> Target {
  guard let checksum = checksums[name], Context.environment["PYTHON_MOBILE_LOCAL"] == nil else {
    return .binaryTarget(name: name, path: "build/ios/artifacts/\(name).xcframework")
  }
  return .binaryTarget(name: name, url: "\(releases)/\(name).xcframework.zip", checksum: checksum)
}

let package = Package(
  name: "python-mobile",
  platforms: [.iOS(.v15)],
  products: [
    .library(name: "PythonMobile", targets: ["PythonMobile"])
  ],
  targets: [
    binary("Python"),
    .target(
      name: "CPythonRuntime",
      dependencies: ["Python"],
      path: "native/CPythonRuntime"
    ),
    .target(
      name: "PythonMobile",
      dependencies: ["CPythonRuntime"],
      path: "ios/Sources/PythonMobile"
    ),
    .testTarget(
      name: "PythonMobileTests",
      dependencies: ["PythonMobile"],
      path: "ios/Tests/PythonMobileTests"
    ),
  ]
)
