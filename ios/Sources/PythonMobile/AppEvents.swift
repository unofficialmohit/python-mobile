import UIKit

/// Tells `python_mobile.lifecycle` when the app goes to the background and when it comes back.
///
/// iOS reports both on the main thread. That one must not wait for Python's lock, so Python is called on another
/// thread. It isn't the one for the app's own calls, because a long call would delay the events.
enum AppEvents {
  private static let thread = PythonThread(name: "python-events", stackSize: Python.stackSize)

  static func observe() {
    observe(UIApplication.didEnterBackgroundNotification) {
      let finished = DispatchSemaphore(value: 0)
      thread.enqueue {
        notify("pause")
        finished.signal()
      }
      // without this, iOS may suspend the app before the functions have finished
      ProcessInfo.processInfo.performExpiringActivity(withReason: "on_pause in Python") { isExpired in
        if isExpired { finished.signal() } else { finished.wait() }
      }
    }
    observe(UIApplication.willEnterForegroundNotification) {
      thread.enqueue { notify("resume") }
    }
  }

  private static func observe(_ name: Notification.Name, _ body: @escaping @Sendable () -> Void) {
    _ = NotificationCenter.default.addObserver(forName: name, object: nil, queue: nil) { _ in body() }
  }

  private static func notify(_ event: String) {
    do {
      _ = try Interpreter.call("python_mobile.lifecycle", "notify", [.string(event)], [:])
    } catch {
      NSLog("python-mobile: Python doesn't know of the event %@: %@", event, "\(error)")
    }
  }
}
