import Foundation

/// A value that crossed the border between Swift and Python.
public enum PythonValue: Equatable, Sendable {
  case none
  case bool(Bool)
  case int(Int)
  case double(Double)
  case string(String)
  case bytes(Data)
  case array([PythonValue])
  case dictionary([String: PythonValue])
}

extension PythonValue {
  public var isNone: Bool { self == .none }

  public var boolValue: Bool? {
    if case .bool(let value) = self { value } else { nil }
  }

  public var intValue: Int? {
    if case .int(let value) = self { value } else { nil }
  }

  /// The number, also when Python returned an `int`.
  public var doubleValue: Double? {
    switch self {
    case .double(let value): value
    case .int(let value): Double(value)
    default: nil
    }
  }

  public var stringValue: String? {
    if case .string(let value) = self { value } else { nil }
  }

  public var bytesValue: Data? {
    if case .bytes(let value) = self { value } else { nil }
  }

  public var arrayValue: [PythonValue]? {
    if case .array(let value) = self { value } else { nil }
  }

  public var dictionaryValue: [String: PythonValue]? {
    if case .dictionary(let value) = self { value } else { nil }
  }

  /// The value for `key`, or nil when this is no dictionary or has no such key.
  public subscript(key: String) -> PythonValue? { dictionaryValue?[key] }

  /// The item at `index`, or nil when this is no array or is shorter.
  public subscript(index: Int) -> PythonValue? {
    guard let items = arrayValue, items.indices.contains(index) else { return nil }
    return items[index]
  }
}
