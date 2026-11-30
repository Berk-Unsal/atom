// Test-only SDK launch through public AppKit; excluded from app resources.
import AppKit
import Foundation

struct LaunchConfig: Decodable {
    let workspace: String
    let executable: String
    let root: String
    let environment: [String: String]
    let ownerPID: Int32
}
guard CommandLine.arguments.count == 2 else { exit(1) }
let input = URL(fileURLWithPath: CommandLine.arguments[1]).resolvingSymlinksInPath()
let config = try JSONDecoder().decode(LaunchConfig.self, from: Data(contentsOf: input))
let workspace = URL(fileURLWithPath: config.workspace).resolvingSymlinksInPath()
let executable = URL(fileURLWithPath: config.executable).resolvingSymlinksInPath()
let root = URL(fileURLWithPath: config.root).resolvingSymlinksInPath()
let attributes = try FileManager.default.attributesOfItem(atPath: workspace.path)
let allowedEnvironment: Set<String> = ["PATH", "LANG", "LC_ALL", "TMPDIR", "ATOM_DESKTOP_TEST_PROFILE", "ATOM_DESKTOP_TEST_RESOURCES", "ATOM_DESKTOP_DEV_SERVER"]
let profile = URL(fileURLWithPath: config.environment["ATOM_DESKTOP_TEST_PROFILE"] ?? "/").resolvingSymlinksInPath()
let resources = URL(fileURLWithPath: config.environment["ATOM_DESKTOP_TEST_RESOURCES"] ?? "/").resolvingSymlinksInPath()
guard workspace.lastPathComponent.hasPrefix("atom-native-lifecycle-"), input.deletingLastPathComponent() == workspace,
      (attributes[.ownerAccountID] as? NSNumber)?.uint32Value == getuid(),
      (attributes[.posixPermissions] as? NSNumber)?.intValue == 0o700,
      executable == root.appendingPathComponent("node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"),
      profile == workspace.appendingPathComponent("profile"),
      resources == workspace.appendingPathComponent("resources"),
      config.environment["ATOM_DESKTOP_DEV_SERVER"] == "http://127.0.0.1:5173",
      Set(config.environment.keys).isSubset(of: allowedEnvironment),
      config.ownerPID > 1, let owner = NSRunningApplication(processIdentifier: config.ownerPID),
      owner.executableURL?.resolvingSymlinksInPath() == executable, !owner.isTerminated else {
    fputs("Owned SDK lifecycle configuration required\n", stderr); exit(1)
}
let configuration = NSWorkspace.OpenConfiguration()
configuration.activates = true
configuration.createsNewApplicationInstance = true
configuration.allowsRunningApplicationSubstitution = false
configuration.addsToRecentItems = false
configuration.hidesOthers = false
configuration.promptsUserIfNeeded = false
configuration.arguments = ["--no-proxy-server", "--host-resolver-rules=MAP tile.openstreetmap.org ~NOTFOUND", root.path]
configuration.environment = config.environment
let bundle = executable.deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
let deadline = Date().addingTimeInterval(10)
var second: NSRunningApplication?
func fail() {
    // Assigned only after exact executable/distinct-process checks.
    if let second = second, !second.isTerminated { second.forceTerminate() }
    fputs("Owned second instance failed to launch and exit within 10 seconds\n", stderr); exit(1)
}
func observeExit(_ target: NSRunningApplication) {
    if target.isTerminated {
        let result: [String: Any] = ["pid": target.processIdentifier, "executable_verified": true, "second_instance_exited": true]
        let bytes = try! JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
        print(String(decoding: bytes, as: UTF8.self)); exit(0)
    }
    if Date() >= deadline { fail() }
    DispatchQueue.main.asyncAfter(deadline: .now()+0.025) { observeExit(target) }
}
NSWorkspace.shared.openApplication(at: bundle, configuration: configuration) { target, error in
    guard error == nil, let target = target, target.processIdentifier != config.ownerPID,
          target.executableURL?.resolvingSymlinksInPath() == executable else { fail(); return }
    second = target
    observeExit(target)
}
DispatchQueue.main.asyncAfter(deadline: .now()+10) { fail() }
RunLoop.main.run()
