import Foundation

#if SWIFT_PACKAGE
  import CPythonRuntime
#endif

/// Owns one reference to a Python object. Create, use and drop it only while holding Python's lock.
struct PythonObject: ~Copyable {
  let pointer: OpaquePointer

  /// Takes over a new reference; nil means that Python raised an exception.
  init(owning pointer: OpaquePointer?) throws {
    guard let pointer else { throw Interpreter.pendingError() }
    self.pointer = pointer
  }

  init(_ value: PythonValue) throws {
    try self.init(owning: Self.create(value))
  }

  deinit { pm_object_release(pointer) }

  /// Gives the reference to the caller instead of releasing it.
  consuming func relinquish() -> OpaquePointer {
    let pointer = pointer
    discard self
    return pointer
  }

  func value() throws -> PythonValue { try Self.value(of: pointer, depth: 0) }

  /// Returns a new reference, or nil when Python raised an exception.
  private static func create(_ value: PythonValue) throws -> OpaquePointer? {
    switch value {
    case .none: return pm_none()
    case .bool(let value): return pm_from_bool(value)
    case .int(let value): return pm_from_int(Int64(value))
    case .double(let value): return pm_from_double(value)
    case .string(var value):
      return value.withUTF8 { text in
        text.withMemoryRebound(to: CChar.self) { pm_from_string($0.baseAddress, $0.count) }
      }
    case .bytes(let value):
      return value.withUnsafeBytes { pm_from_bytes($0.baseAddress, $0.count) }
    case .array(let items):
      let list = try PythonObject(owning: pm_list_new())
      for item in items {
        let object = try PythonObject(item)
        guard pm_list_append(list.pointer, object.pointer) else { throw Interpreter.pendingError() }
      }
      return list.relinquish()
    case .dictionary(let entries):
      let dict = try PythonObject(owning: pm_dict_new())
      for (key, item) in entries {
        let name = try PythonObject(.string(key))
        let object = try PythonObject(item)
        guard pm_dict_set(dict.pointer, name.pointer, object.pointer) else { throw Interpreter.pendingError() }
      }
      return dict.relinquish()
    }
  }

  /// Deeper nesting is taken for a structure that contains itself.
  private static let maximumDepth = 200

  private static func value(of object: OpaquePointer, depth: Int) throws -> PythonValue {
    guard depth < maximumDepth else {
      throw PythonError.unsupportedResult("it is nested more than \(maximumDepth) levels deep")
    }
    switch pm_kind_of(object) {
    case PM_KIND_NONE: return .none
    case PM_KIND_BOOL: return .bool(pm_to_bool(object))
    case PM_KIND_INT:
      var number: Int64 = 0
      guard pm_to_int(object, &number) else { throw Interpreter.pendingError() }
      return .int(Int(number))
    case PM_KIND_DOUBLE: return .double(pm_to_double(object))
    case PM_KIND_STRING: return .string(try string(object))
    case PM_KIND_BYTES:
      var length = 0
      let bytes = pm_to_bytes(object, &length)
      return .bytes(bytes.map { Data(bytes: $0, count: length) } ?? Data())
    case PM_KIND_SEQUENCE: return .array(try array(object, depth: depth + 1))
    case PM_KIND_DICT: return .dictionary(try dictionary(object, depth: depth + 1))
    default:
      throw PythonError.unsupportedResult("\(String(cString: pm_type_name(object))) has no Swift type")
    }
  }

  private static func string(_ object: OpaquePointer) throws -> String {
    var length = 0
    guard let text = pm_to_string(object, &length) else { throw Interpreter.pendingError() }
    return text.withMemoryRebound(to: UInt8.self, capacity: length) {
      String(decoding: UnsafeBufferPointer(start: $0, count: length), as: UTF8.self)
    }
  }

  private static func array(_ object: OpaquePointer, depth: Int) throws -> [PythonValue] {
    let list = try PythonObject(owning: pm_to_list(object))
    var items: [PythonValue] = []
    for index in 0..<pm_list_count(list.pointer) {
      items.append(try value(of: pm_list_get(list.pointer, index), depth: depth))
    }
    return items
  }

  private static func dictionary(_ object: OpaquePointer, depth: Int) throws -> [String: PythonValue] {
    var entries: [String: PythonValue] = [:]
    var position = 0
    var key: OpaquePointer?
    var item: OpaquePointer?
    while pm_dict_next(object, &position, &key, &item), let key, let item {
      guard pm_kind_of(key) == PM_KIND_STRING else {
        throw PythonError.unsupportedResult("a dictionary key is \(String(cString: pm_type_name(key))), not str")
      }
      entries[try string(key)] = try value(of: item, depth: depth)
    }
    return entries
  }
}
