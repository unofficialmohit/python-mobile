import Foundation
import UIKit
import XCTest

@testable import PythonMobile

/// The interpreter can start only once per process, so every test shares the same one.
final class PythonTests: XCTestCase {
  private let python = Python.shared

  override func setUp() async throws {
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent("python-tests")
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
    try """
    import sys
    def echo(value=None, **keywords): return keywords or value
    def fail(message): raise ValueError(message)
    def make(source): return eval(source)
    def loop():
        items = []; items.append(items); return items
    """.write(to: folder.appendingPathComponent("sample.py"), atomically: true, encoding: .utf8)
    try await python.start(
      PythonConfiguration(modulePaths: [folder], environment: ["PM_TEST": "on"]))
  }

  func testValuesSurviveTheRoundTrip() async throws {
    let values: [PythonValue] = [
      .none, .bool(true), .bool(false), .int(0), .int(-1), .int(.max), .int(.min), .double(0.1),
      .double(.infinity), .string(""), .string("ü 👩‍👩‍👧 \0 end"), .bytes(Data()), .bytes(Data([0, 255, 0])),
      .array([]), .array([.int(1), .array([.none])]), .dictionary([:]),
      .dictionary(["": .int(1), "a\0b": .dictionary(["ü": .bool(true)])]),
    ]
    for value in values {
      let result = try await python.call("sample", "echo", value)
      XCTAssertEqual(result, value)
    }
  }

  func testSwiftTypesAndKeywords() async throws {
    let missing: String? = nil
    let result = try await python.call(
      "sample", "echo",
      keywords: ["a": 1, "b": "text", "c": [1.5], "d": missing, "e": ["k": true]])
    XCTAssertEqual(result["a"]?.intValue, 1)
    XCTAssertEqual(result["b"]?.stringValue, "text")
    XCTAssertEqual(result["c"]?[0]?.doubleValue, 1.5)
    XCTAssertEqual(result["d"]?.isNone, true)
    XCTAssertEqual(result["e"]?["k"]?.boolValue, true)
    XCTAssertNil(result["f"])
    XCTAssertNil(result["c"]?[1])
  }

  func testTuplesAndSetsBecomeArrays() async throws {
    let tuple = try await python.call("sample", "make", "(1, 'a')")
    XCTAssertEqual(tuple, .array([.int(1), .string("a")]))
    let set = try await python.call("sample", "make", "{7}")
    XCTAssertEqual(set, .array([.int(7)]))
  }

  func testExceptionKeepsTypeMessageAndTraceback() async throws {
    do {
      try await python.call("sample", "fail", "wrong input")
      XCTFail("expected an exception")
    } catch PythonError.exception(let type, let message, let traceback) {
      XCTAssertEqual(type, "ValueError")
      XCTAssertEqual(message, "wrong input")
      XCTAssertTrue(traceback.contains("sample.py"), traceback)
      XCTAssertTrue(traceback.contains("raise ValueError(message)"), traceback)
    }
    let next = try await python.call("sample", "echo", 1)
    XCTAssertEqual(next, .int(1), "an exception must not affect the next call")
  }

  func testMissingModuleAndFunction() async throws {
    await assertException("ModuleNotFoundError") { try await self.python.call("no_such_module", "f") }
    await assertException("AttributeError") { try await self.python.call("sample", "no_such_function") }
  }

  func testResultsWithoutSwiftType() async throws {
    await assertException("OverflowError") { try await self.python.call("sample", "make", "2**64") }
    for source in ["object()", "{1: 2}", "[1j]"] {
      await assertUnsupported { try await self.python.call("sample", "make", source) }
    }
    await assertUnsupported { try await self.python.call("sample", "loop") }
  }

  func testRunKeepsNamesAndReportsErrors() async throws {
    try await python.run("counter = 41\ncounter += 1")
    let counter = try await python.call("sample", "make", "sys.modules['__main__'].counter")
    XCTAssertEqual(counter, .int(42))
    await assertException("SyntaxError") {
      try await self.python.run("x = = 1")
      return .none
    }
  }

  func testConfigurationReachesPython() async throws {
    let value = try await python.call("os", "getenv", "PM_TEST")
    XCTAssertEqual(value, .string("on"))
  }

  func testConcurrentCallsAllUsePythonsMainThread() async throws {
    let source = "__import__('threading').current_thread() is __import__('threading').main_thread()"
    try await withThrowingTaskGroup(of: PythonValue.self) { group in
      for _ in 0..<50 { group.addTask { [python] in try await python.call("sample", "make", source) } }
      for try await onMainThread in group { XCTAssertEqual(onMainThread, .bool(true)) }
    }
  }

  func testRepeatedCallsDoNotLeakObjects() async throws {
    let argument = PythonValue.array([.string("text"), .dictionary(["key": .bytes(Data(count: 64))])])
    let count = { [python] in try await python.call("sys", "getallocatedblocks").intValue ?? 0 }
    for _ in 0..<50 { try await python.call("sample", "echo", argument) }
    let before = try await count()
    for _ in 0..<2000 { try await python.call("sample", "echo", argument) }
    let after = try await count()
    XCTAssertLessThan(after - before, 200)
  }

  func testCancelledTaskDoesNotCallPython() async throws {
    let task = Task { [python] in
      withUnsafeCurrentTask { $0?.cancel() }
      return try await python.call("sample", "echo", 1)
    }
    do {
      _ = try await task.value
      XCTFail("expected a cancellation")
    } catch is CancellationError {}
  }

  /// Posts what iOS posts, because a test can't leave its app. Each event has a function that fails before the others.
  func testFunctionsRunWhenTheAppLeavesAndComesBack() async throws {
    try await python.run(
      """
      import threading
      from python_mobile.lifecycle import on_pause, on_resume

      events = []
      changed = threading.Condition()

      def record(event):
          with changed:
              events.append(event)
              changed.notify_all()

      def wait_for_events(count):
          with changed:
              changed.wait_for(lambda: len(events) >= count, timeout=10)
              return events

      def fail():
          raise ValueError("on purpose")

      on_pause(fail)
      on_pause(lambda: record("pause"))
      on_resume(fail)
      on_resume(lambda: record("resume"))
      """)
    // the call itself keeps the Python thread busy while it waits
    let first = Task { [python] in try await python.call("__main__", "wait_for_events", 2) }
    await post(UIApplication.didEnterBackgroundNotification)
    await post(UIApplication.willEnterForegroundNotification)
    let events = try await first.value
    XCTAssertEqual(events, .array([.string("pause"), .string("resume")]))

    // unlike CDLL, PyDLL keeps Python's lock
    let busy = Task { [python] in try await python.run("import ctypes; ctypes.PyDLL(None).sleep(3)") }
    try await Task.sleep(nanoseconds: 500_000_000)
    let start = Date()
    await post(UIApplication.didEnterBackgroundNotification)
    await post(UIApplication.willEnterForegroundNotification)
    XCTAssertLessThan(Date().timeIntervalSince(start), 1, "the interface must not wait for Python's lock")
    try await busy.value
    let all = try await python.call("__main__", "wait_for_events", 4)
    XCTAssertEqual(all.arrayValue?.compactMap(\.stringValue), ["pause", "resume", "pause", "resume"])
  }

  private func assertException(
    _ expected: String, line: UInt = #line, _ body: () async throws -> PythonValue
  ) async {
    do {
      let value = try await body()
      XCTFail("expected \(expected), got \(value)", line: line)
    } catch PythonError.exception(let type, _, _) {
      XCTAssertEqual(type, expected, line: line)
    } catch {
      XCTFail("expected \(expected), got \(error)", line: line)
    }
  }

  private func assertUnsupported(
    line: UInt = #line, _ body: () async throws -> PythonValue
  ) async {
    do {
      let value = try await body()
      XCTFail("expected an error, got \(value)", line: line)
    } catch PythonError.unsupportedResult {
    } catch {
      XCTFail("expected unsupportedResult, got \(error)", line: line)
    }
  }
}

@MainActor private func post(_ name: Notification.Name) {
  NotificationCenter.default.post(name: name, object: nil)
}
