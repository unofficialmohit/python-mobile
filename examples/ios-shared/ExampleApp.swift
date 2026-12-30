import PythonMobile
import SwiftUI

/// Runs the checks in device-tests/ and shows their results. Both example apps use this file.
@main
struct ExampleApp: App {
  var body: some Scene {
    WindowGroup { ResultsView() }
  }
}

struct CheckResult: Identifiable, Encodable {
  let name: String
  let ok: Bool
  let detail: String

  var id: String { name }

  init(name: String, ok: Bool, detail: String) {
    self.name = name
    self.ok = ok
    self.detail = detail
  }

  init?(_ value: PythonValue) {
    guard let name = value["name"]?.stringValue, let ok = value["ok"]?.boolValue else { return nil }
    self.init(name: name, ok: ok, detail: value["detail"]?.stringValue ?? "")
  }
}

struct ResultsView: View {
  @State private var results: [CheckResult] = []

  var body: some View {
    NavigationView {
      List(results) { result in
        VStack(alignment: .leading) {
          Label(result.name, systemImage: result.ok ? "checkmark.circle" : "xmark.octagon")
            .foregroundColor(result.ok ? .green : .red)
          Text(result.detail).font(.caption)
        }
      }
      .navigationTitle("Python on this device")
    }
    .task {
      results = await runChecks()
      if CommandLine.arguments.contains("--run-device-tests") { reportAndExit(results) }
    }
  }
}

private func runChecks() async -> [CheckResult] {
  do {
    let start = Date()
    let checks = Bundle.main.bundleURL.appendingPathComponent("device-tests")
    try await Python.shared.start(PythonConfiguration(modulePaths: [checks]))
    let milliseconds = Int(Date().timeIntervalSince(start) * 1000)
    let values = try await Python.shared.call("device_checks", "run").arrayValue ?? []
    let started = CheckResult(name: "start", ok: true, detail: "\(milliseconds) ms")
    return [started] + values.compactMap(CheckResult.init)
  } catch {
    return [CheckResult(name: "start", ok: false, detail: error.localizedDescription)]
  }
}

/// Lets `python-mobile-tools verify-ios` read the results.
private func reportAndExit(_ results: [CheckResult]) -> Never {
  for result in results {
    guard let json = try? JSONEncoder().encode(result) else { continue }
    print("DEVICE_TEST " + String(decoding: json, as: UTF8.self))
  }
  print("DEVICE_TESTS_FINISHED")
  fflush(stdout)
  exit(results.allSatisfy(\.ok) ? 0 : 1)
}
