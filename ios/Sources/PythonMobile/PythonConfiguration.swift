import Foundation

/// How ``Python/start(_:)`` sets up the interpreter.
public struct PythonConfiguration: Sendable {
  public enum Output: Sendable {
    /// `print` writes to the system log, visible in Xcode and Console.
    case systemLog
    /// `print` writes to the app's standard output.
    case standardOutput
  }

  /// Folders with the app's own Python modules, searched before everything else.
  public var modulePaths: [URL]
  /// Values for Python's `os.environ`.
  public var environment: [String: String]
  public var output: Output

  /// - Parameter modulePaths: By default the folder `python` in the app's resources, if there is one.
  public init(
    modulePaths: [URL]? = nil,
    environment: [String: String] = [:],
    output: Output = .systemLog
  ) {
    self.modulePaths = modulePaths ?? Self.defaultModulePaths
    self.environment = environment
    self.output = output
  }

  private static var defaultModulePaths: [URL] {
    [Bundle.main.url(forResource: "python", withExtension: nil)].compactMap { $0 }
  }
}
