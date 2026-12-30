import Foundation

/// One background thread that runs jobs in the order they arrive.
///
/// Swift's own thread pool doesn't fit: its threads change between calls, while Python ties its main thread and objects
/// such as SQLite connections to one, and their stacks are too small for deep Python recursion.
final class PythonThread: @unchecked Sendable {
  private let name: String
  private let stackSize: Int
  private let condition = NSCondition()
  // both guarded by `condition`
  private var jobs: [@Sendable () -> Void] = []
  private var isStarted = false

  init(name: String, stackSize: Int) {
    self.name = name
    self.stackSize = stackSize
  }

  func perform<Result: Sendable>(
    _ body: @escaping @Sendable () throws -> Result
  ) async throws -> Result {
    try await withCheckedThrowingContinuation { continuation in
      enqueue { continuation.resume(with: Swift.Result { try body() }) }
    }
  }

  private func enqueue(_ job: @escaping @Sendable () -> Void) {
    condition.withLock {
      jobs.append(job)
      if !isStarted {
        isStarted = true
        launch()
      }
      condition.signal()
    }
  }

  private func launch() {
    let thread = Thread { [self] in
      while true { autoreleasepool { nextJob()() } }
    }
    thread.name = name
    thread.stackSize = stackSize
    thread.qualityOfService = .userInitiated
    thread.start()
  }

  private func nextJob() -> @Sendable () -> Void {
    condition.withLock {
      while jobs.isEmpty { condition.wait() }
      return jobs.removeFirst()
    }
  }
}
