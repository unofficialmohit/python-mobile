// swift-tools-version: 6.0
// Generated from versions.toml by `uv run python-mobile-tools render`. Do not edit.
import PackageDescription

let releases = "https://github.com/unofficialmohit/python-mobile/releases/download/0.1.1"
let checksums: [String: String] = ["Python": "4e7b1f9747ead7765c98eba7806d6ecc6c49747283ea7b0732df26f3622993a5"]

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
