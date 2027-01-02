import Foundation

#if SWIFT_PACKAGE
  import CPythonRuntime
#endif

/// The Python interpreter inside this app.
///
/// ```swift
/// try await Python.shared.start()
/// let title = try await Python.shared.call("my_scraper", "fetch_title", "https://example.com")
/// print(title.stringValue ?? "no title")
/// ```
///
/// All calls run one after another on a single background thread, which Python sees as its main thread. A call that
/// never returns, such as a server, blocks the ones after it: start those in a `threading.Thread` from Python.
public final class Python: Sendable {
  /// A process can hold only one interpreter.
  public static let shared = Python()

  static let stackSize = 16 << 20  // enough for deep Python recursion

  private let thread = PythonThread(name: "python", stackSize: stackSize)
  private let state = InterpreterState()

  private init() {}

  /// Starts the interpreter. Calling it again does nothing: the first configuration stays in use.
  ///
  /// Python can't be restarted in the same process, so a failed start fails the same way every time.
  public func start(_ configuration: PythonConfiguration = PythonConfiguration()) async throws {
    try await thread.perform { [state] in
      try state.startOnce {
        try Interpreter.start(configuration)
        AppEvents.observe()
      }
    }
  }

  /// Imports `module`, calls its `function` and returns the result.
  ///
  /// Results can be `None`, numbers, text, bytes, lists, tuples, sets and dictionaries with text keys. For anything
  /// else, convert it in Python first, for example with `dataclasses.asdict`.
  ///
  /// - Throws: ``PythonError/exception(type:message:traceback:)`` when the Python code raises.
  @discardableResult
  public func call(
    _ module: String,
    _ function: String,
    _ arguments: any PythonConvertible...,
    keywords: [String: any PythonConvertible] = [:]
  ) async throws -> PythonValue {
    let arguments = arguments.map(\.pythonValue)
    let keywords = keywords.mapValues(\.pythonValue)
    return try await perform {
      try Interpreter.call(module, function, arguments, keywords)
    }
  }

  /// Runs statements in Python's `__main__` module. Names defined there stay available for later calls.
  public func run(_ source: String) async throws {
    try await perform { try Interpreter.run(source) }
  }

  private func perform<Result: Sendable>(
    _ body: @escaping @Sendable () throws -> Result
  ) async throws -> Result {
    try Task.checkCancellation()
    return try await thread.perform { [state] in
      try state.requireRunning()
      return try body()
    }
  }
}

/// Whether the interpreter runs. Used only on the Python thread, so it needs no lock.
private final class InterpreterState: @unchecked Sendable {
  private var outcome: Result<Void, any Error>?

  func startOnce(_ start: () throws -> Void) throws {
    if outcome == nil { outcome = Result { try start() } }
    try outcome?.get()
  }

  func requireRunning() throws {
    guard let outcome else { throw PythonError.notStarted }
    try outcome.get()
  }
}
