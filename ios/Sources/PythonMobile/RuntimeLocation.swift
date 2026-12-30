import Foundation

#if SWIFT_PACKAGE
  import CPythonRuntime
#endif

/// Where the interpreter's files are inside the app.
struct RuntimeLocation {
  /// Python.framework, which holds the standard library in `lib/`.
  let home: URL
  /// Python looks for compiled modules in `Frameworks/` next to this file.
  let executable: URL
  /// The folders with packages, such as the one that `python-mobile sync` creates.
  let packages: [URL]

  static func find() throws -> RuntimeLocation {
    guard let path = pm_library_path() else {
      throw PythonError.startFailed("Python.framework is not loaded")
    }
    // Starting from the library also works in an app extension, whose own bundle has no Frameworks folder.
    let framework = URL(fileURLWithPath: String(cString: path)).deletingLastPathComponent()
    guard FileManager.default.fileExists(atPath: framework.appendingPathComponent("lib").path) else {
      throw PythonError.startFailed("the standard library is missing from \(framework.path)")
    }
    let app = framework.deletingLastPathComponent().deletingLastPathComponent()
    let name = Bundle(url: app)?.executableURL?.lastPathComponent ?? "python"
    return RuntimeLocation(
      home: framework,
      executable: app.appendingPathComponent(name),
      packages: try packages(for: framework))
  }

  /// The folder `site-packages` of every framework in the app that has one.
  private static func packages(for python: URL) throws -> [URL] {
    let files = FileManager.default
    let version = Bundle(url: python)?.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
    return try files.contentsOfDirectory(
      at: python.deletingLastPathComponent(), includingPropertiesForKeys: nil
    )
    .sorted { $0.path < $1.path }
    .compactMap { framework in
      let folder = framework.appendingPathComponent("site-packages")
      guard files.fileExists(atPath: folder.path) else { return nil }
      let series = Bundle(url: framework)?.infoDictionary?["PythonMobileSeries"] as? String ?? ""
      guard version.hasPrefix("\(series).") else {
        throw PythonError.startFailed(
          "\(framework.lastPathComponent) is for Python \(series), but the app has \(version). "
            + "Run `python-mobile sync` again.")
      }
      return folder
    }
  }
}
