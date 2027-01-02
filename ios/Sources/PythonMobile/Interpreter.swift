import Foundation

#if SWIFT_PACKAGE
  import CPythonRuntime
#endif

/// Calls into the C runtime. Everything here must run on the Python thread, or `call` on that of ``AppEvents``.
enum Interpreter {
  static func start(_ configuration: PythonConfiguration) throws {
    let location = try RuntimeLocation.find()
    // read by python_mobile.paths
    setenv("PYTHON_MOBILE_PACKAGES", location.packages.map(\.path).joined(separator: ":"), 1)
    let useSystemLog = configuration.output == .systemLog
    if let message = pm_start(location.home.path, location.executable.path, useSystemLog) {
      defer { free(message) }
      throw PythonError.startFailed(String(cString: message))
    }
    _ = try call(
      "python_mobile.startup", "configure",
      [configuration.modulePaths.map(\.path).pythonValue, configuration.environment.pythonValue],
      [:])
  }

  static func run(_ source: String) throws {
    try withLock {
      guard pm_run(source) else { throw pendingError() }
    }
  }

  static func call(
    _ module: String, _ function: String, _ arguments: [PythonValue], _ keywords: [String: PythonValue]
  ) throws -> PythonValue {
    try withLock {
      let list = try PythonObject(.array(arguments))
      let dict = try PythonObject(.dictionary(keywords))
      let result = try PythonObject(owning: pm_call(module, function, list.pointer, dict.pointer))
      return try result.value()
    }
  }

  /// The exception that made a C function return NULL or false.
  static func pendingError() -> PythonError {
    var error = pm_error()
    guard pm_error_take(&error) else {
      return .exception(type: "SystemError", message: "Python failed without an exception", traceback: "")
    }
    defer { pm_error_free(&error) }
    return .exception(
      type: String(cString: error.type),
      message: String(cString: error.message),
      traceback: String(cString: error.traceback))
  }

  private static func withLock<Result>(_ body: () throws -> Result) rethrows -> Result {
    let state = pm_gil_acquire()
    defer { pm_gil_release(state) }
    return try body()
  }
}
