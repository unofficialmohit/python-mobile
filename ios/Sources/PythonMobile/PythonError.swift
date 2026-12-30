import Foundation

public enum PythonError: Error, Equatable, Sendable {
  /// ``Python/start(_:)`` has not been called.
  case notStarted
  /// The interpreter could not start.
  case startFailed(String)
  /// Python code raised an exception.
  case exception(type: String, message: String, traceback: String)
  /// The result holds something that has no Swift counterpart.
  case unsupportedResult(String)
}

extension PythonError: LocalizedError {
  public var errorDescription: String? {
    switch self {
    case .notStarted: "Python has not been started: call Python.shared.start() first."
    case .startFailed(let reason): "Python could not start: \(reason)"
    case .exception(let type, let message, _): message.isEmpty ? type : "\(type): \(message)"
    case .unsupportedResult(let reason): "The Python result can't be converted: \(reason)"
    }
  }
}
