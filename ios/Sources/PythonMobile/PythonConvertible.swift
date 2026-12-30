import Foundation

/// A Swift type that can be passed to Python.
public protocol PythonConvertible: Sendable {
  var pythonValue: PythonValue { get }
}

extension PythonValue: PythonConvertible {
  public var pythonValue: PythonValue { self }
}

extension Bool: PythonConvertible {
  public var pythonValue: PythonValue { .bool(self) }
}

extension Int: PythonConvertible {
  public var pythonValue: PythonValue { .int(self) }
}

extension Double: PythonConvertible {
  public var pythonValue: PythonValue { .double(self) }
}

extension String: PythonConvertible {
  public var pythonValue: PythonValue { .string(self) }
}

extension Data: PythonConvertible {
  public var pythonValue: PythonValue { .bytes(self) }
}

extension URL: PythonConvertible {
  /// The path of a file, or the address of anything else.
  public var pythonValue: PythonValue { .string(isFileURL ? path : absoluteString) }
}

extension Optional: PythonConvertible where Wrapped: PythonConvertible {
  public var pythonValue: PythonValue { self?.pythonValue ?? .none }
}

extension Array: PythonConvertible where Element: PythonConvertible {
  public var pythonValue: PythonValue { .array(map(\.pythonValue)) }
}

extension Dictionary: PythonConvertible where Key == String, Value: PythonConvertible {
  public var pythonValue: PythonValue { .dictionary(mapValues(\.pythonValue)) }
}
